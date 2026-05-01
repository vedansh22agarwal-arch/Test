import streamlit as st
import PyPDF2
import openai
import requests
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get API keys from environment variables
openai.api_key = os.getenv("OPENAI_API_KEY", "")
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")

st.set_page_config(page_title="Fact-Check AI Tool", page_icon="📄", layout="wide")
st.title("📄 Fact-Check AI Tool")

# Check if API keys are configured
if not openai.api_key or not SERPER_API_KEY:
    st.warning("⚠️ Please set OPENAI_API_KEY and SERPER_API_KEY environment variables or Streamlit secrets")
    st.stop()

def extract_text(file):
    """Extract text from PDF file"""
    try:
        reader = PyPDF2.PdfReader(file)
        text = ""
        for page in reader.pages:
            text += page.extract_text()
        return text
    except Exception as e:
        st.error(f"Error extracting PDF text: {e}")
        return None

def extract_claims(text):
    """Extract factual claims from text using OpenAI"""
    try:
        prompt = f"""Extract 5-10 specific factual claims, numbers, or statistics from this text. 
        Return each claim on a new line. Only claims that can be verified.
        Text: {text[:2000]}"""  # Limit to first 2000 chars to save tokens
        
        response = openai.ChatCompletion.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=500
        )
        
        claims = response['choices'][0]['message']['content'].strip().split("\n")
        # Filter out empty claims and numbered prefixes
        claims = [claim.strip().lstrip("0123456789.-) ") for claim in claims if claim.strip()]
        return claims
    except Exception as e:
        st.error(f"Error extracting claims: {e}")
        return []

def verify_claim(claim):
    """Verify a claim using Serper API"""
    try:
        url = "https://google.serper.dev/search"
        headers = {"X-API-KEY": SERPER_API_KEY}
        data = {"q": claim, "num": 5}
        
        response = requests.post(url, headers=headers, json=data, timeout=10)
        response.raise_for_status()
        results = response.json()
        
        if "organic" in results and len(results["organic"]) > 0:
            snippet = results["organic"][0]["snippet"]
            source_url = results["organic"][0].get("link", "N/A")
            
            # Simple keyword matching
            claim_words = set(claim.lower().split())
            snippet_words = set(snippet.lower().split())
            match_ratio = len(claim_words & snippet_words) / len(claim_words) if claim_words else 0
            
            if match_ratio > 0.3:  # At least 30% word overlap
                return "✅ Verified", snippet, source_url
            else:
                return "⚠️ Needs Verification", snippet, source_url
        else:
            return "❌ No Sources Found", "No reliable source found for this claim", "N/A"
    except requests.exceptions.Timeout:
        return "⏱️ Timeout", "Search request timed out", "N/A"
    except Exception as e:
        return "❌ Error", str(e), "N/A"

# File uploader
uploaded_file = st.file_uploader("Upload PDF", type="pdf")

if uploaded_file:
    with st.spinner("Extracting text from PDF..."):
        text = extract_text(uploaded_file)
    
    if text:
        st.success(f"✅ Extracted {len(text)} characters from PDF")
        
        with st.spinner("Extracting claims from text..."):
            claims = extract_claims(text)
        
        if claims:
            st.subheader(f"Found {len(claims)} Claims to Verify")
            
            # Create columns for better layout
            col1, col2, col3 = st.columns([2, 2, 1])
            col1.write("**Claim**")
            col2.write("**Source/Verification**")
            col3.write("**Status**")
            st.divider()
            
            for i, claim in enumerate(claims):
                if claim.strip():
                    with st.spinner(f"Verifying claim {i+1}/{len(claims)}..."):
                        status, source, url = verify_claim(claim)
                    
                    col1, col2, col3 = st.columns([2, 2, 1])
                    col1.write(f"**{i+1}. {claim}**")
                    with col2:
                        st.write(source)
                        if url != "N/A":
                            st.caption(f"[View Source]({url})")
                    col3.write(status)
                    st.divider()
        else:
            st.warning("No claims could be extracted from the text")
else:
    st.info("📤 Upload a PDF file to get started!")
