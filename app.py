import re
import pandas as pd
import streamlit as st
from openai import OpenAI
from supabase import create_client

st.set_page_config(page_title="AI Lead & Support Agent", page_icon="💼", layout="wide")
st.title("💼 AI Customer Support & Lead Capture Agent")

# --- CONNECT TO SUPABASE ---
supabase_url = st.secrets.get("SUPABASE_URL", "")
supabase_key = st.secrets.get("SUPABASE_KEY", "")
supabase = create_client(supabase_url, supabase_key) if (supabase_url and supabase_key) else None

# --- SIDEBAR: BUSINESS SETUP ---
with st.sidebar:
    st.header("1. API & Business Info")
    api_key = st.secrets.get("GROQ_API_KEY", "") or st.text_input("Groq API Key (gsk_...)", type="password")
    
    business_name = st.text_input("Business Name", value="Apex Homes & Properties")
    business_details = st.text_area(
        "Services, Prices & FAQs",
        height=180,
        value=(
            "- We sell and rent apartments and land in Abuja and Lagos.\n"
            "- 2-bedroom apartments start at ₦45,000,000 or ₦3,500,000/year rent.\n"
            "- Inspection days: Tuesday, Thursday, and Saturday (10 AM - 4 PM).\n"
            "- Goal: Answer questions clearly, then politely ask for the customer's Name and Phone/WhatsApp number to book an inspection or callback."
        )
    )
    model_name = st.text_input("Model ID", value="openai/gpt-oss-120b")

    st.header("2. Captured Leads (Permanent DB)")
    if supabase:
        try:
            res = supabase.table("leads").select("business, name, contact, interest, created_at").order("created_at", desc=True).execute()
            if res.data:
                leads_df = pd.DataFrame(res.data)
                st.dataframe(leads_df, use_container_width=True)
                st.download_button(
                    "Download Leads CSV",
                    data=leads_df.to_csv(index=False),
                    file_name="captured_leads.csv",
                    mime="text/csv"
                )
            else:
                st.info("No leads captured yet. When a chat includes a name and phone/email, it saves permanently here.")
        except Exception as e:
            st.error(f"Database read error: {e}")
    else:
        st.warning("Add SUPABASE_URL and SUPABASE_KEY to Streamlit Secrets.")

if not api_key:
    st.warning("Add GROQ_API_KEY to Streamlit Secrets or paste it in the sidebar.")
    st.stop()

GROQ_URL = "".join(["ht", "tps://", "api.", "groq", ".com/", "openai/", "v1"])
client = OpenAI(api_key=api_key, base_url=GROQ_URL)

system_instruction = f"""
You are the 24/7 customer support and sales assistant for {business_name}.
Use ONLY the business details below to answer questions accurately. If something isn't listed, say you will connect them with the team and ask for their name and phone/WhatsApp number.

BUSINESS DETAILS:
{business_details}

LEAD CAPTURE RULE:
Whenever a user shares their name, phone number, or email, confirm their details politely and end your reply with a clean tag on a new line in this exact format:
LEAD_SAVED: Name=<name> | Contact=<phone_or_email> | Interest=<what_they_want>
"""

if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "assistant", "content": f"Hi! Welcome to {business_name}. How can I help you today?"}
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

def save_lead_if_present(reply_text: str):
    match = re.search(r"LEAD_SAVED:\s*Name=(.*?)\s*\|\s*Contact=(.*?)\s*\|\s*Interest=(.*)", reply_text)
    if match:
        if supabase:
            supabase.table("leads").insert({
                "business": business_name,
                "name": match.group(1).strip(),
                "contact": match.group(2).strip(),
                "interest": match.group(3).strip(),
            }).execute()
        return re.sub(r"\n?LEAD_SAVED:.*", "", reply_text).strip()
    return reply_text

if prompt := st.chat_input("Ask about prices, services, or booking..."):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    api_messages = [{"role": "system", "content": system_instruction}] + st.session_state.messages

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            response = client.chat.completions.create(
                model=model_name,
                messages=api_messages,
                max_tokens=500,
            )
            raw_reply = response.choices[0].message.content or ""
            clean_reply = save_lead_if_present(raw_reply)
            st.markdown(clean_reply)

    st.session_state.messages.append({"role": "assistant", "content": clean_reply})

