import boto3

db = boto3.resource("dynamodb")

history_tbl = db.Table("FogMode_SegmentHistory")
durations = [310, 315, 325, 330, 340, 355, 365, 380, 395, 420]
for i, mins in enumerate(durations):
  history_tbl.put_item(
      Item={
          "route_segment": "CNB#NDLS",
          "run_id": f"HIST-{i+1}",
          "train_no": f"1230{i}",
          "duration_mins": mins,
      }
  )

sched_tbl = db.Table("FogMode_Schedules")
alternatives = [
    ("12459", 1020),  # 17:00
    ("12029", 1080),  # 18:00
    ("12903", 1155),  # 19:15
    ("18237", 1230),  # 20:30
]
for train, dep_mins in alternatives:
  sched_tbl.put_item(
      Item={
          "route_key": "NDLS#ASR",
          "dep_time_mins": dep_mins,
          "train_no": train,
      }
  )

print("Seeded DynamoDB successfully.")