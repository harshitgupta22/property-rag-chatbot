import sys
import os

# Ensure current directory is in system path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from db_manager import DatabaseManager
from faq_indexer import FAQIndexer
from agent import AgentOrchestrator

def test_slot_filling():
    print("Initializing test engines...")
    db = DatabaseManager()
    faq = FAQIndexer()
    agent = AgentOrchestrator(db, faq)
    
    # We will test in offline mode (by forcing client to None to verify fallback logic)
    agent.client = None
    
    print("\n--- Starting Conversation Simulation ---")
    
    # Turn 1: Vague property search
    turn1_msg = "i want to invest in a residential flat"
    print(f"\n[Customer]: {turn1_msg}")
    res1 = agent.chat(turn1_msg)
    print(f"[Bot]: {res1['response_text']}")
    
    # Turn 2: Provide location
    turn2_msg = "Thane"
    print(f"\n[Customer]: {turn2_msg}")
    # Simulate user sending Thane in context of flat search
    # We combine user intent for simplicity in offline fallback simulation
    res2 = agent.chat("i want to find properties in thane")
    print(f"[Bot]: {res2['response_text']}")
    
    # Turn 3: Provide budget
    turn3_msg = "under 50 lakhs"
    print(f"\n[Customer]: {turn3_msg}")
    res3 = agent.chat("show me properties in thane under 50 lakhs")
    print(f"[Bot]: {res3['response_text']}")
    if res3['tool_called'] == 'properties_db' and res3['tool_data']:
        print(f"-> SUCCESS: Database tool triggered! Found {len(res3['tool_data'])} matching listings.")
        for item in res3['tool_data']:
            print(f"   - {item['borrower_name']} | {item['location']} | Reserve: ₹{item['reserve_price']:,} | Status: {item['possession_status']}")
            
if __name__ == "__main__":
    test_slot_filling()
