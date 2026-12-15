# SupportGen AI
**Intelligent Customer Support Platform** — a Flask + Gemini + Pinecone project demonstrating RAG, semantic retrieval, function calling, conversation history, and human escalation.

## Features
- Customer support chat powered by Gemini.
- FAQ knowledge base stored as JSON.
- Gemini embeddings + Pinecone semantic retrieval.
- RAG context passed into the AI support agent.
- Gemini function calling to create human support tickets.
- SQLite conversation history and ticket storage.
- Source references shown below AI responses.
- Responsive enterprise dashboard with Overview, Inbox, AI Assistant, Knowledge Base, Escalations, Analytics and Settings.
- Loading, empty, and error states.

## Tech stack
**Frontend:** HTML5, CSS3, JavaScript  
**Backend:** Python, Flask  
**LLM + embeddings:** Google Gemini API (`google-genai`)  
**Vector database:** Pinecone  
**Local persistence:** SQLite

## Folder structure
```text
SupportGen_AI/
├── app.py
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── data/
│   └── faq_knowledge_base.json
├── services/
│   ├── __init__.py
│   ├── ai_agent.py
│   ├── database.py
│   └── knowledge.py
├── static/
│   ├── css/style.css
│   └── js/app.js
└── templates/
    └── index.html
```

## Run locally (Windows)
1. Install Python 3.11 or newer.
2. Open this folder in VS Code.
3. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Copy `.env.example` to `.env`.
6. Add your Gemini API key and Pinecone API key in `.env`.
7. Run:
   ```bash
   python app.py
   ```
8. Open `http://127.0.0.1:5000`.

## Configure Pinecone
Create a Pinecone account and generate an API key. Set `PINECONE_INDEX` in `.env` to an index that already exists in your Pinecone project. The app reuses that index and does not create serverless indexes automatically. If the configured name is missing, it looks for an existing index with the configured dimension; if none is available, it reports the available index names. The default embedding dimension is **768**, so the Pinecone index must also use 768 dimensions and cosine similarity.

## Index the FAQ knowledge base
1. Start the Flask app.
2. Open **Knowledge Base** from the sidebar.
3. Click **Index FAQ knowledge**.
4. Wait for the confirmation message.
The FAQ records are embedded with Gemini and upserted to Pinecone. Run indexing again after changing the FAQ JSON.

## Test the AI agent
Try:
- How can I track my order?
- What is your return policy?
- My payment failed but money was deducted. What should I do?
- I need to speak to a human about my refund.

The final example can trigger the Gemini function call that creates a support ticket. Review it under **Escalations**.

## How RAG works in this project
1. The customer submits a query.
2. Gemini converts the query into an embedding.
3. Pinecone retrieves semantically similar FAQ entries.
4. Retrieved text is added to the model's prompt as grounding context.
5. Gemini writes an answer using the retrieved information.
6. If the customer needs human help, the model can call the `create_support_ticket` function.
7. Conversation messages and support tickets are saved in SQLite.

## Important notes
- The dashboard's overview analytics and sample inbox rows are demonstration data; chat history and escalation tickets are stored locally in SQLite.
- This is a local academic/demo implementation. For production, add authentication, authorization, rate limiting, CSRF protection, request validation, secure ticket access, privacy controls, logging, and a hosted persistent database.
- Do not commit `.env`, API keys, or the SQLite database to GitHub.
- Never ask customers for passwords, one-time passcodes, or full payment card details.
- Gemini model availability can vary by API account and region. If the configured model is unavailable, update `GEMINI_MODEL` to a model enabled for your API key.
