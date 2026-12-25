"""How well the language model finds the KPI that a question is about.

Run after "python -m api.assistant":  python tests/assistant_eval.py
A wrong pick is worse than asking back, so the script fails only on too many wrong picks.
"""
import sys
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from api.app import data_folder  # noqa: E402
from api.assistant import Assistant, model_folder  # noqa: E402

QUESTIONS = {
    "hr": [
        ("How many people work here?", "headcount"), ("Chúng ta có bao nhiêu nhân viên?", "headcount"),
        ("How many people left the company in 2026?", "departures"), ("Có bao nhiêu người nghỉ việc năm 2026?", "departures"),
        ("What share of staff are women?", "female_ratio"), ("Tỷ lệ nữ là bao nhiêu?", "female_ratio"),
        ("How old are our employees on average?", "average_age"), ("Tuổi trung bình của nhân viên?", "average_age"),
        ("How many people did we recruit in Q1 2026?", "new_hires"), ("Tuyển mới được bao nhiêu người trong quý 1?", "new_hires"),
        ("How long do people stay with us on average?", "average_tenure_years"), ("Thâm niên trung bình?", "average_tenure_years"),
        ("How many days off did people take?", "leave_days"), ("Tổng số ngày nghỉ phép?", "leave_days"),
        ("How much overtime do people work each month?", "average_monthly_overtime_hours"), ("Số giờ làm thêm trung bình mỗi tháng?", "average_monthly_overtime_hours"),
        ("How often are people absent?", "absence_rate"), ("Tỷ lệ vắng mặt?", "absence_rate"),
        ("How many people changed department?", "transfers"), ("Bao nhiêu người được điều chuyển?", "transfers"),
        ("What share of courses were finished?", "training_completion_rate"), ("Tỷ lệ hoàn thành đào tạo?", "training_completion_rate"),
        ("What is the weather today?", None), ("Giá vàng hôm nay?", None)],
    "sales": [
        ("How much money did we make in 2026?", "revenue"), ("Doanh thu năm 2026 là bao nhiêu?", "revenue"),
        ("How many purchases were there?", "orders"), ("Có bao nhiêu đơn hàng?", "orders"),
        ("How many items did we sell?", "units_sold"), ("Bán được bao nhiêu sản phẩm?", "units_sold"),
        ("How much does a customer spend per order?", "average_order_value"), ("Giá trị trung bình mỗi đơn hàng?", "average_order_value"),
        ("How much profit did we make?", "gross_profit"), ("Lợi nhuận gộp?", "gross_profit"),
        ("What did the goods cost us?", "cost_of_sales"), ("Giá vốn hàng bán?", "cost_of_sales"),
        ("Did we reach the target?", "target_attainment"), ("Tỷ lệ đạt mục tiêu doanh số?", "target_attainment"),
        ("How many products come back?", "return_rate"), ("Tỷ lệ trả hàng?", "return_rate"),
        ("Who won the football match?", None)]}

load_dotenv(ROOT / ".env")
assistant = Assistant(model_folder(data_folder()))
count = {"right": 0, "asked, right one offered": 0, "asked, right one missing": 0, "wrong": 0}
for name, questions in QUESTIONS.items():
    metrics = yaml.safe_load((ROOT / f"models/{name}.yaml").read_text(encoding="utf-8"))["metrics"]
    items = {m["name"]: [m["label"], *m.get("synonyms", []), m.get("description", "")] for m in metrics if not m.get("hidden")}
    for question, expected in questions:
        r = assistant.match(question, items)
        if r["pick"]:
            result = "right" if r["pick"] == expected else "wrong"
        elif expected is None:
            result = "asked, right one missing" if r["choices"] else "right"
        else:
            result = "asked, right one offered" if expected in r["choices"] else "asked, right one missing"
        count[result] += 1
        if result != "right":
            print(f"{result}: {question} -> {r['pick'] or r['choices']} ({r['score']}), expected {expected}")
print(count)
sys.exit(count["wrong"] > 2)
