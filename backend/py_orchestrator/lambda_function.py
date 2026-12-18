import base64
import json
import os
import boto3
from boto3.dynamodb.conditions import Key

db = boto3.resource("dynamodb")
sns = boto3.client("sns")
lam = boto3.client("lambda")

trips_tbl = db.Table("FogMode_ActiveTrips")
hist_tbl = db.Table("FogMode_SegmentHistory")
sched_tbl = db.Table("FogMode_Schedules")
SNS_ARN = os.environ.get("SNS_TOPIC_ARN", "")
CPP_FN = os.environ.get("CPP_ENGINE_FN", "FogModeCppEngine")


def resp_json(status, payload):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(payload),
    }


def eval_trip(trip):
    buf = max(0, int(trip.get("platform_buffer", 15)))
    seg = f"{trip['last_station']}#{trip['interchange']}"
    rows = hist_tbl.query(
        KeyConditionExpression=Key("route_segment").eq(seg)
    ).get("Items", [])
    durs = [int(r["duration_mins"]) for r in rows]

    resp = lam.invoke(
        FunctionName=CPP_FN,
        InvocationType="RequestResponse",
        Payload=json.dumps({
            "current_mins": int(trip["current_mins"]),
            "train_b_dep_mins": int(trip["train_b_dep_mins"]),
            "platform_buffer": buf,
            "durations": durs,
        }),
    )
    payload_raw = resp["Payload"].read().decode("utf-8")
    if resp.get("FunctionError"):
        raise RuntimeError(f"C++ engine error: {payload_raw}")
    calc = json.loads(payload_raw)

    est_arr_mins = int(calc.get("avg_arr_mins", 0))
    min_dep_mins = (est_arr_mins + buf) % 1440
    rk = f"{trip['interchange']}#{trip['destination']}"
    alt_rows = sched_tbl.query(
        KeyConditionExpression=Key("route_key").eq(rk)
        & Key("dep_time_mins").gte(min_dep_mins)
    ).get("Items", [])[:3]

    backups = [
        {
            "train_no": x["train_no"],
            "departure": (
                f"{(int(x['dep_time_mins']) % 1440) // 60:02d}:"
                f"{int(x['dep_time_mins']) % 60:02d}"
            ),
        }
        for x in alt_rows
    ]
    return calc, backups


def lambda_handler(event, context):
    if not isinstance(event, dict):
        return resp_json(400, {"error": "Invalid event format."})

    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    if method == "OPTIONS":
        return {"statusCode": 204, "headers": {"Content-Type": "application/json"}, "body": ""}

    if event.get("source") == "aws.events" or event.get("action") == "check_all":
        alerts_sent = 0
        for t in trips_tbl.scan().get("Items", []):
            calc, backups = eval_trip(t)
            if calc["prob"] < 60.0 and not t.get("alerted", False):
                b_str = (
                    ", ".join(f"{b['train_no']} ({b['departure']})" for b in backups)
                    or "None"
                )
                if SNS_ARN:
                    sns.publish(
                        TopicArn=SNS_ARN,
                        Subject="Fog Mode: Connection Risk",
                        Message=(
                            f"{t['train_a']}->{t['train_b']} at {t['interchange']}: "
                            f"{calc['prob']}% catch chance. Next options: {b_str}"
                        ),
                    )
                t["alerted"] = True
                trips_tbl.put_item(Item=t)
                alerts_sent += 1
        return resp_json(200, {"ok": True, "alerts_sent": alerts_sent})

    try:
        raw_body = event.get("body")
        if isinstance(raw_body, str):
            if event.get("isBase64Encoded"):
                raw_body = base64.b64decode(raw_body).decode("utf-8")
            body = json.loads(raw_body) if raw_body else {}
        else:
            body = event

        required = [
            "train_a",
            "train_b",
            "last_station",
            "interchange",
            "destination",
            "current_mins",
            "train_b_dep_mins",
        ]
        missing = [k for k in required if k not in body or body[k] in ("", None)]
        if missing:
            return resp_json(400, {"error": f"Missing required fields: {', '.join(missing)}"})

        train_a = str(body["train_a"]).strip()
        train_b = str(body["train_b"]).strip()
        last_station = str(body["last_station"]).strip().upper()
        interchange = str(body["interchange"]).strip().upper()
        destination = str(body["destination"]).strip().upper()

        trip = {
            "trip_id": f"{train_a}-{train_b}-{interchange}",
            "train_a": train_a,
            "train_b": train_b,
            "last_station": last_station,
            "interchange": interchange,
            "destination": destination,
            "current_mins": int(body["current_mins"]),
            "train_b_dep_mins": int(body["train_b_dep_mins"]),
            "platform_buffer": max(0, int(body.get("platform_buffer", 15))),
            "alerted": False,
        }

        calc, backups = eval_trip(trip)
        trips_tbl.put_item(Item=trip)

        return resp_json(200, {
            "catch_probability_percent": calc["prob"],
            "based_on_past_runs": calc["runs"],
            "estimated_arrival": calc["avg_arr"],
            "next_train_options": backups,
        })
    except (ValueError, TypeError, json.JSONDecodeError) as e:
        return resp_json(400, {"error": f"Invalid input: {e}"})
    except Exception as e:
        return resp_json(500, {"error": str(e)})