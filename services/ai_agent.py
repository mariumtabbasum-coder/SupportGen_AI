import os, json
from google import genai
from google.genai import types
from services.database import get_history, create_ticket

SYSTEM_PROMPT = """
You are SupportGen AI, a professional and empathetic customer support agent.
Rules:
1. Answer using the supplied knowledge-base context whenever relevant.
2. Never invent policies, prices, order statuses, refunds, or account details.
3. If the knowledge base does not contain a reliable answer, clearly say so and offer human support.
4. Be concise, friendly, and action-oriented. Ask one question at a time.
5. You may use the create_support_ticket function when the customer explicitly asks for a human,
   reports an unresolved issue, or the answer cannot safely be provided from the knowledge base.
6. Never claim an action succeeded unless the tool confirms it.
"""

def create_support_ticket_tool(customer_name: str, email: str, subject: str, issue: str, priority: str):
    """Create a human support ticket for a customer issue."""
    return create_ticket(customer_name, email, subject, issue, priority)

class SupportAgent:
    def __init__(self, knowledge):
        self.knowledge = knowledge
        key = os.getenv("GEMINI_API_KEY")
        try:
            self.client = genai.Client(api_key=key) if key else None
        except Exception as exc:
            self.client = None
            print(f"Gemini client unavailable: {exc}")

    def reply(self, message, session_id):
        if not self.client:
            raise RuntimeError("GEMINI_API_KEY is missing.")
        matches = self.knowledge.search(message)
        context = "\n\n".join([m["text"] for m in matches]) if matches else "No relevant knowledge-base results found."
        history = get_history(session_id, limit=12)
        conversation = []
        for item in history[:-1]:
            role = "user" if item["role"] == "user" else "model"
            conversation.append(types.Content(role=role, parts=[types.Part(text=item["content"])]))
        conversation.append(types.Content(role="user", parts=[types.Part(text=
            f"Customer message: {message}\n\nRetrieved knowledge-base context:\n{context}\n\n"
            "Use the context carefully. If it is insufficient, do not guess; offer human support."
        )]))

        declaration = types.FunctionDeclaration(
            name="create_support_ticket",
            description="Create a human support ticket when the customer requests a human or needs unresolved help.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "customer_name": types.Schema(type=types.Type.STRING, description="Customer name or Website visitor"),
                    "email": types.Schema(type=types.Type.STRING, description="Customer email, empty if unknown"),
                    "subject": types.Schema(type=types.Type.STRING, description="Short ticket subject"),
                    "issue": types.Schema(type=types.Type.STRING, description="Summary of the customer issue"),
                    "priority": types.Schema(type=types.Type.STRING, enum=["Low", "Normal", "High"])
                },
                required=["customer_name", "email", "subject", "issue", "priority"]
            )
        )
        tool = types.Tool(function_declarations=[declaration])
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            tools=[tool],
            temperature=0.35
        )
        response = self.client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            contents=conversation,
            config=config
        )
        ticket = None
        parts = response.candidates[0].content.parts if response.candidates else []
        function_calls = [part.function_call for part in parts if getattr(part, "function_call", None)]
        if function_calls:
            call = function_calls[0]
            args = dict(call.args)
            ticket = create_support_ticket_tool(**args)
            followup = types.Content(role="user", parts=[types.Part.from_function_response(
                name=call.name, response={"result": ticket}
            )])
            final_response = self.client.models.generate_content(
                model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                contents=conversation + [response.candidates[0].content, followup],
                config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT, temperature=0.35)
            )
            answer = final_response.text or "Your request has been sent to human support."
        else:
            answer = response.text or "I couldn't prepare an answer. Would you like me to connect you with human support?"
        sources = [{"question": m["question"], "category": m["category"], "score": m["score"]} for m in matches]
        return {"answer": answer, "sources": sources, "ticket": ticket,
                "escalated": bool(ticket), "confidence": "Grounded" if matches else "Needs review"}
