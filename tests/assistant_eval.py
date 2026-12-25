"""How well the language model finds the KPI that a question is about.

Run after "python -m api.assistant":  python tests/assistant_eval.py
A wrong pick is worse than asking back, so the script fails only on too many wrong picks.
"""
import json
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

# Written after the thresholds were set and never used to tune them, so this is the honest measure
UNSEEN = {
    "hr": [
        ("What is the size of our workforce?", "headcount"), ("Công ty hiện có bao nhiêu người?", "headcount"),
        ("Number of female staff", "female_headcount"), ("Số lượng nhân viên nữ?", "female_headcount"),
        ("What percentage quit?", "turnover_rate"), ("Tỷ lệ nghỉ việc là bao nhiêu?", "turnover_rate"),
        ("How many employees resigned?", "departures"), ("Số nhân viên thôi việc?", "departures"),
        ("How many newcomers joined us?", "new_hires"), ("Có bao nhiêu nhân viên mới?", "new_hires"),
        ("Did the workforce grow or shrink?", "net_growth"), ("Nhân sự tăng ròng bao nhiêu?", "net_growth"),
        ("Share of staff with a master's degree or higher?", "postgraduate_ratio"), ("Tỷ lệ nhân viên có bằng sau đại học?", "postgraduate_ratio"),
        ("How many hours of training did each person get?", "average_training_hours"), ("Mỗi người được đào tạo bao nhiêu giờ?", "average_training_hours"),
        ("How many people attended training?", "employees_trained"), ("Bao nhiêu người đã tham gia đào tạo?", "employees_trained"),
        ("Total working days", "days_worked"), ("Tổng số ngày công?", "days_worked"),
        ("Who is the president of France?", None), ("Hôm nay ăn gì?", None)],
    "sales": [
        ("What was our turnover last year?", "revenue"), ("Tổng tiền bán hàng?", "revenue"),
        ("Number of orders", "orders"), ("Số lượng đơn đặt hàng?", "orders"),
        ("Quantity sold", "units_sold"), ("Số lượng hàng đã bán?", "units_sold"),
        ("Average basket value", "average_order_value"), ("Trung bình mỗi đơn bao nhiêu tiền?", "average_order_value"),
        ("What percentage of revenue is profit?", "gross_margin"), ("Biên lợi nhuận là bao nhiêu?", "gross_margin"),
        ("What revenue are the stores supposed to reach?", "sales_target"), ("Mục tiêu doanh số là bao nhiêu?", "sales_target"),
        ("What share of the target did we achieve?", "target_attainment"), ("Đạt bao nhiêu phần trăm chỉ tiêu?", "target_attainment"),
        ("What percentage of goods are sent back?", "return_rate"), ("Khách trả lại hàng nhiều không?", "return_rate"),
        ("Thời tiết ngày mai thế nào?", None)]}


def catalog(name):
    metrics = yaml.safe_load((ROOT / f"models/{name}.yaml").read_text(encoding="utf-8"))["metrics"]
    return {m["name"]: [m["label"], *m.get("synonyms", []), m.get("description", "")] for m in metrics if not m.get("hidden")}


load_dotenv(ROOT / ".env")
assistant = Assistant(model_folder(data_folder()))
if "--scores" in sys.argv:
    # One line per question: closeness x 100 to every text of every KPI, to tune the rules without the model
    assistant.load()
    for name in QUESTIONS:
        items = catalog(name)
        print("KPIS", name, json.dumps({k: len([t for t in v if t]) for k, v in items.items()}, separators=(",", ":")))
        for part, questions in (("seen", QUESTIONS), ("unseen", UNSEEN)):
            for question, expected in questions[name]:
                print(part, name, json.dumps([question, expected, [[assistant.closeness(question, t) for t in v if t] for v in items.values()]], ensure_ascii=False, separators=(",", ":")))
    sys.exit()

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
