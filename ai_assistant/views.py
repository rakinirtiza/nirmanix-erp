
from django.shortcuts import render
from django.http import JsonResponse
from .services import ask_nirmanix_ai


def chat(request):
    question = ""
    answer = ""

    if request.method == "POST":
        question = request.POST.get("question", "").strip()

        if question:
            answer = ask_nirmanix_ai(question)
        else:
            answer = "Please enter a question."

    return render(
        request,
        "ai_assistant/chat.html",
        {
            "question": question,
            "answer": answer,
        }
    )


def chat_api(request):
    if request.method != "POST":
        return JsonResponse(
            {"error": "POST method required"},
            status=405
        )

    question = request.POST.get("question", "").strip()

    if not question:
        return JsonResponse(
            {"answer": "Please enter a question."},
            status=400
        )

    answer = ask_nirmanix_ai(question)

    return JsonResponse({
        "answer": answer
    })
