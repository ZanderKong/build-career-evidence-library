class UserSimulator:
    def __init__(self, response_bank):
        self.response_bank = response_bank
        self.used = set()

    def answer(self, question):
        for item in self.response_bank.get("responses", []):
            if item["id"] not in self.used and any(keyword in question for keyword in item["keywords"]):
                self.used.add(item["id"])
                return item["answer"]
        fallback = self.response_bank.get("fallback", "我目前只能确认这些信息，其他内容请标记为未知。")
        return fallback
