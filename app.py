"""
Flask web interface for the Website Trust Evaluator.
Run:  python3 app.py
"""

from flask import Flask, render_template, request, jsonify
from trust_evaluator import (evaluate, top_concerns, build_statistical_summary,
                              LOG_ODDS_PRIOR, P_PRIOR)

app = Flask(__name__)


def report_to_dict(report):
    prob  = round(report.probability * 100, 1)
    worst = top_concerns(report, 3)
    ci    = report.confidence_interval
    
    if prob >= 80:
        conclusion = "The site shows strong trust indicators. Likely legitimate."
        level_key  = "reliable"
    elif prob >= 60:
        conclusion = "The site appears mostly trustworthy, but some signals warrant caution."
        level_key  = "fair"
    elif prob >= 40:
        conclusion = "Several suspicious signals detected. Proceed with caution."
        level_key  = "suspicious"
    else:
        conclusion = "Multiple red flags identified. This site appears HIGH RISK."
        level_key  = "danger"

    return {
        "url":          report.url,
        "probability":  prob,
        "risk_level":   report.risk_level.strip(),
        "level_key":    level_key,
        "conclusion":   conclusion,
        "confidence":   report.confidence_label,
        "ci_low":       round(ci[0] * 100, 1),
        "ci_high":      round(ci[1] * 100, 1),
        "log_odds_prior":     round(LOG_ODDS_PRIOR, 3),
        "log_odds_posterior": round(report.log_odds_posterior, 3),
        "signals": [
            {
                "name":   s.label,
                "log_lr": round(s.log_lr, 3),
                "lr":     round(s.likelihood_ratio, 3),
                "observed": s.observed,
                "note":   s.note,
            }
            for s in sorted(report.signals, key=lambda x: x.log_lr)
        ],
        "top_concerns": [
            {"name": s.label, "log_lr": round(s.log_lr, 3), "note": s.note}
            for s in worst
        ],
        "statistical_summary": build_statistical_summary(report),
        "fetch_error": report.fetch_error,
    }


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    data = request.get_json(force=True)
    url  = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400
    try:
        report = evaluate(url)
        if not report.site_exists:
            return jsonify({
                "site_not_found": True,
                "url":    report.url,
                "reason": report.not_found_reason,
            })
        return jsonify(report_to_dict(report))
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


if __name__ == "__main__":
    app.run(debug=True, port=5050)
