import os
from openai import OpenAI

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

vs = client.vector_stores.create(name="mkplace-pharma-policies")
print("VECTOR_STORE_ID =", vs.id)

f = client.files.create(
    file=open("data/policies.md", "rb"),
    purpose="assistants"
)

client.vector_stores.files.create(
    vector_store_id=vs.id,
    file_id=f.id
)

print("OK: policies.md indexado no vector store")
