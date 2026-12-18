#include <aws/lambda-runtime/runtime.h>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace aws::lambda_runtime;

static int get_int(const std::string& s, const std::string& k, int def = 0) {
    auto p = s.find("\"" + k + "\"");
    if (p == std::string::npos) return def;
    p = s.find(':', p);
    if (p == std::string::npos) return def;
    ++p;
    while (p < s.size() && (s[p] == ' ' || s[p] == '\t' || s[p] == '\n' || s[p] == '\r' || s[p] == '"')) {
        ++p;
    }
    if (p >= s.size()) return def;
    try {
        return std::stoi(s.substr(p));
    } catch (const std::exception&) {
        return def;
    }
}

static std::vector<int> get_arr(const std::string& s, const std::string& k) {
    std::vector<int> v;
    auto p = s.find("\"" + k + "\"");
    if (p == std::string::npos) return v;
    auto l = s.find('[', p);
    if (l == std::string::npos) return v;
    auto r = s.find(']', l);
    if (r == std::string::npos || r <= l) return v;
    std::string sub = s.substr(l + 1, r - l - 1);
    for (char& c : sub) {
        if (c == ',' || c == '\t' || c == '\n' || c == '\r') c = ' ';
    }
    std::stringstream ss(sub);
    int x;
    while (ss >> x) v.push_back(x);
    return v;
}

static std::string fmt_t(int m) {
    m = ((m % 1440) + 1440) % 1440;
    int h = m / 60;
    int mn = m % 60;
    return (h < 10 ? "0" : "") + std::to_string(h) + ":" + (mn < 10 ? "0" : "") + std::to_string(mn);
}

static invocation_response handler(invocation_request const& req) {
    const std::string& p = req.payload;
    int cur = get_int(p, "current_mins", 600);
    int dep = get_int(p, "train_b_dep_mins", 975);
    int buf = get_int(p, "platform_buffer", 15);
    auto durs = get_arr(p, "durations");

    if (durs.empty()) {
        int fallback = cur + 300;
        return invocation_response::success(
            "{\"prob\":0.0,\"avg_arr_mins\":" + std::to_string(fallback) +
            ",\"avg_arr\":\"" + fmt_t(fallback) + "\",\"runs\":0}",
            "application/json"
        );
    }

    int ok = 0;
    long long sum = 0;
    for (int d : durs) {
        sum += d;
        if (dep - (cur + d) >= buf) ++ok;
    }
    int avg = cur + static_cast<int>(sum / static_cast<long long>(durs.size()));
    double prob = (100.0 * ok) / static_cast<double>(durs.size());

    std::ostringstream out;
    out.precision(1);
    out << std::fixed
        << "{\"prob\":" << prob
        << ",\"avg_arr_mins\":" << avg
        << ",\"avg_arr\":\"" << fmt_t(avg) << "\""
        << ",\"runs\":" << durs.size() << "}";
    return invocation_response::success(out.str(), "application/json");
}

int main() {
    run_handler(handler);
    return 0;
}