"""Quick script to test Groq API key."""
import os
from dotenv import load_dotenv

load_dotenv()

groq_key = os.getenv("GROQ_API_KEY", "")

print(f"GROQ_API_KEY from .env:")
print(f"  Length: {len(groq_key)}")
print(f"  First 10 chars: {groq_key[:10]}..." if len(groq_key) > 10 else "  (empty or too short)")
print(f"  Last 10 chars: ...{groq_key[-10:]}" if len(groq_key) > 10 else "")
print(f"  Has whitespace: {groq_key != groq_key.strip()}")
print(f"  Stripped length: {len(groq_key.strip())}")

if groq_key:
    print("\n✅ API key found in .env")
    print("Try testing with:")
    print("  from groq import Groq")
    print(f"  client = Groq(api_key='{groq_key[:10]}...')")
else:
    print("\n❌ No API key found!")
    print("Make sure your .env file has:")
    print("  GROQ_API_KEY=your_actual_key_here")


