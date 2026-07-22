from .base import InterviewAdapter


class ManualAdapter(InterviewAdapter):
    def next_questions(self, public_profile, transcript, mode, skill_text):
        turn = len([item for item in transcript if item["role"] == "assistant"])
        if mode == "skill":
            scripted = [
                "请选一个最能证明贡献的项目：当时要解决什么问题？",
                "其中哪些行动由你亲自完成、主导、参与或团队共同完成？",
                "产生了什么结果或状态变化，有什么来源，哪些内容允许公开？",
            ]
        else:
            scripted = ["请介绍你的工作经历。", "还有什么要补充的吗？", "能量化一下吗？"]
        return [scripted[min(turn, len(scripted) - 1)]]
