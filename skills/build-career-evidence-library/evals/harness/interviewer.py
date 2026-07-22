def conduct_interview(adapter, simulator, public_profile, mode, skill_text, turns=3):
    transcript = [{"role": "user", "content": public_profile["opening"]}]
    questions = 0
    for _ in range(turns):
        batch = adapter.next_questions(public_profile, transcript, mode, skill_text)[:3]
        for question in batch:
            transcript.append({"role": "assistant", "content": question})
            transcript.append({"role": "user", "content": simulator.answer(question)})
            questions += 1
    return transcript, questions
