import json

from bot import Chatbot

bot = Chatbot()
with open("test_queries.json", encoding="utf-8") as handle:
    cases = json.load(handle)
wrong = [(q, want, bot.reply(q)["intent"]) for q, want in cases if bot.reply(q)["intent"] != want]
print(f"Accuracy: {(len(cases) - len(wrong)) / len(cases):.0%} on {len(cases)} test questions")
for question, want, got in wrong:
    print(f"  wrong: {question!r} expected {want}, got {got}")
