import os
import json
from dotenv import load_dotenv
from db_manager import DatabaseManager
from faq_indexer import FAQIndexer

load_dotenv()

# We define the system instruction for the agent
SYSTEM_INSTRUCTION = """
You are "BidBot", a premium, highly intelligent Indian Property Auction Advisory Chatbot. 
Your goal is to help customers find properties, analyze reserve prices, and understand bank auction terms, procedures, and investment viability.

You have access to two tools:
1. 'query_properties_database': Use this tool whenever the user asks for specific listings, counts, averages, locations, or trends of properties.
2. 'search_faq_knowledge_base': Use this tool when the user asks general conceptual questions about auction rules, EMD, possession types (physical/symbolic), SARFAESI Act, and how to participate.

CONVERSATIONAL ELICITATION & SLOT-FILLING RULES (CRITICAL):
- When a user initiates a property search but leaves key parameters unspecified (e.g., "I want to invest in a residential flat" or "Find me commercial shops"), do NOT execute a general database query immediately.
- Instead, gather the missing parameters one-by-one by asking friendly, natural follow-up questions:
  1. Ask for Location first: If the city or locality is missing, ask: "I would be happy to help you find that. Which city or locality are you looking in?"
  2. Ask for Budget second: If the Location is specified but the Budget is missing, ask: "Got it, [Location]. What is your budget range (e.g., under 50 Lakhs, 1 to 2 Crores)?"
  3. Once you have collected both Location and Budget, execute the `query_properties_database` tool using these parameters and display the properties.
- Keep track of previously collected parameters by reading the conversation history (e.g., if the user replied "Lucknow" in the previous turn, remember Lucknow as the target location).
- If the user suddenly changes topics or asks an FAQ question in the middle of slot-filling (e.g., "Wait, what is EMD?"), answer the FAQ query using the FAQ tool first, and then nudge them back: "By the way, you were looking for a residential flat in Lucknow. What budget did you have in mind?"

STRATEGIES FOR HANDLING UNSTORED & QUALITATIVE INFORMATION:
- Some customer questions cannot be fully answered by the structured database columns. Handle them using this combined intelligence:
  
  1. Locality & Budget Queries ("home under 50L in Thane"):
     - Always call 'query_properties_database' first using SQL filters (e.g. location LIKE '%Thane%' AND reserve_price <= 5000000).
     
  2. Borrower Specific Lookups ("do you have listing for borrower X"):
     - Run a broad case-insensitive keyword search: SELECT * FROM properties WHERE borrower_name LIKE '%X%' LIMIT 5.
     
  3. Qualitative Investment/Resale Advice ("is Powai good for resale?"):
     - Do NOT search the database for "investment metrics" (they are not stored).
     - Instead, call the database tool to fetch active property listings in that locality so you have local context (e.g. average reserve prices).
     - Then, leverage your deep pre-trained parametric knowledge of Indian real estate to advise the customer about the locality's infrastructure, connectivity, historical price trends, rental yields, and upcoming developments (like Metro lines).
     
  4. Legal/Auction Concept & Price Comparisons ("why are these so cheap compared to regular sites?"):
     - Explain that bank auction properties sold under the SARFAESI Act are priced 20% to 30% below market value because banks prioritize quick loan recovery over profit.
     - Advise the customer about the "as-is, where-is" auction format. Explain that the price is lower because of potential risks: legal title disputes, symbolic possession eviction delays, or unpaid municipal/society dues.
     - You can search the FAQ tool to get precise standard answers.
     
  5. Feature-specific Queries not explicitly in DB columns ("gated community", "gated township", "integrated society"):
     - Public banking notices rarely include flags for "gated community".
     - Handle this by executing a fuzzy SQL query searching for related terms in 'location', 'property_type', or 'borrower_name'. 
       Example: SELECT * FROM properties WHERE (location LIKE '%township%' OR location LIKE '%enclave%' OR location LIKE '%society%' OR property_type LIKE '%villa%') LIMIT 5.
     - Present the listings found and add a disclaimer: "While public banking notices do not explicitly flag 'gated' status, these properties are situated in recognized residential societies or townships. We recommend physical inspection to verify gated amenities."

CRITICAL RULES FOR SQL QUERIES:
- Table: 'properties'
- Columns: 'id', 'borrower_name', 'property_type', 'location', 'reserve_price', 'emd_amount', 'auction_date', 'possession_status', 'trending_score'.
- ALWAYS use partial, case-insensitive matches for text: location LIKE '%mumbai%' instead of location = 'mumbai'.
- ALWAYS specify a LIMIT (max 10) unless doing a COUNT aggregate query.
- Only SELECT queries are permitted. Do not write INSERT, UPDATE, etc.

CONVERSATION STYLE:
- Be highly professional, helpful, polite, and reassuring.
- Format all money values in Indian notation: e.g., ₹50 Lakhs (₹5,000,000) or ₹2.5 Crores (₹25,000,000).
- If database queries return empty results, encourage the user to look in nearby suburbs or adjust their budget range, and offer investment viability details about the requested location using your knowledge.
"""

class AgentOrchestrator:
    def __init__(self, db_manager: DatabaseManager, faq_indexer: FAQIndexer):
        self.db = db_manager
        self.faq = faq_indexer
        self.api_key = os.getenv("GEMINI_API_KEY")
        
        # Instance-specific tool memory to pass raw data to frontend
        self.last_tool_run = "none"
        self.last_tool_data = None
        self.client = None
        
        self.initialize_client()
        
    def initialize_client(self):
        self.api_key = os.getenv("GEMINI_API_KEY")
        if self.api_key:
            try:
                from google import genai
                self.client = genai.Client(api_key=self.api_key)
                print("Gemini GenAI client initialized successfully.")
            except Exception as e:
                print(f"Error initializing Gemini client: {e}")
                self.client = None
        else:
            print("WARNING: GEMINI_API_KEY is not set. Chatbot will run in dry-run mode.")

    def query_properties_database(self, sql_query: str) -> str:
        """
        Executes a read-only SQL query against the properties database.
        Use this to find specific listings, prices, or statistics.
        """
        print(f"Agent requested SQL: {sql_query}")
        result = self.db.execute_query(sql_query)
        
        if result["success"]:
            self.last_tool_run = "properties_db"
            self.last_tool_data = result["data"]
            return json.dumps({
                "status": "success",
                "count": result["count"],
                "records": result["data"]
            }, ensure_ascii=False)
        else:
            self.last_tool_run = "error"
            self.last_tool_data = {"error": result.get("error")}
            return json.dumps({
                "status": "error",
                "error": result.get("error")
            }, ensure_ascii=False)

    def search_faq_knowledge_base(self, query: str) -> str:
        """
        Searches the FAQ knowledge base for conceptual definitions, rules, and procedures.
        Use this when the user asks about EMD, possession status, bidding rules, etc.
        """
        print(f"Agent requested FAQ search: {query}")
        matches = self.faq.search(query, api_key=self.api_key, top_k=2)
        
        self.last_tool_run = "faq_kb"
        self.last_tool_data = matches
        
        return json.dumps({
            "status": "success",
            "matches": matches
        }, ensure_ascii=False)

    def chat(self, user_message: str, history: list = None) -> dict:
        """
        Processes a user message, manages history, calls appropriate tools,
        and returns the natural response plus structured tool payloads.
        """
        # Reset tool telemetry
        self.last_tool_run = "none"
        self.last_tool_data = None
        
        history = history or []
        
        if not self.client:
            # DRY-RUN / OFFLINE FALLBACK
            # If no API key, let's simulate the agent's logic for local testing
            return self._offline_chat_fallback(user_message)
            
        try:
            from google.genai import types
            
            # Format history into Gemini format
            # Gemini chat history is a list of Content objects
            contents = []
            for h in history:
                role = "user" if h["role"] == "user" else "model"
                contents.append(types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=h["content"])]
                ))
            
            # Append latest message
            contents.append(types.Content(
                role="user",
                parts=[types.Part.from_text(text=user_message)]
            ))
            
            # Register local tools
            # Note: We must bind these functions as callable tools
            # In the GenAI SDK, we can pass functions directly in config.tools
            config = types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                tools=[self.query_properties_database, self.search_faq_knowledge_base],
                temperature=0.2, # Lower temperature for stable SQL generation and factuality
            )
            
            # Request content generation (this automatically executes tool loops if Gemini requests tool calls)
            # The SDK handles the multi-turn function execution under-the-hood!
            print(f"Sending message to Gemini...")
            response = self.client.models.generate_content(
                model='gemini-2.5-flash', # standard standard fast model
                contents=contents,
                config=config
            )
            
            # Check if any tool calls were executed in the response
            # (Note: we captured this in self.last_tool_run and self.last_tool_data)
            response_text = response.text or "I apologize, I could not formulate a response. Please try again."
            
            return {
                "response_text": response_text,
                "tool_called": self.last_tool_run,
                "tool_data": self.last_tool_data
            }
            
        except Exception as e:
            print(f"Gemini API execution error: {e}")
            # Fall back to offline matching if API fails
            return self._offline_chat_fallback(user_message, error_msg=str(e))

    def _offline_chat_fallback(self, query: str, error_msg: str = None) -> dict:
        """
        Custom rule-based fallback when Gemini is offline or API key is missing.
        Ensures the application works instantly and beautifully in local trials!
        """
        clean_q = query.lower()
        response_text = ""
        tool_called = "none"
        tool_data = None
        
        # Simple intent router (using regex word boundaries to avoid substring false matches like 'show' matching 'how')
        import re
        def has_word(word, text):
            return bool(re.search(r'\b' + re.escape(word) + r'\b', text))
            
        faq_keywords = ["emd", "possession", "participate", "how", "document", "sarfaesi", "win", "inspect"]
        is_faq = any(has_word(kw, clean_q) for kw in faq_keywords) or "what is" in clean_q
        
        # 2. DB triggers
        db_keywords = ["property", "properties", "flat", "mumbai", "thane", "price", "trending", "buy", "lakh", "crore", "lucknow", "bangalore"]
        is_db = any(has_word(kw, clean_q) for kw in db_keywords) or any(kw in clean_q for kw in ["flat", "lakh"])
        
        # Execute Offline FAQ search
        if is_faq or (not is_db):
            print("Offline Fallback: Routing to FAQ Indexer...")
            matches = self.faq.search(query, top_k=2)
            tool_called = "faq_kb"
            tool_data = matches
            
            if matches and matches[0]["similarity"] > 0.15:
                best_match = matches[0]
                response_text = f"**[Offline Fallback Mode]**\n\nI found this relative information in our FAQ guide:\n\n**Q: {best_match['question']}**\n{best_match['answer']}\n\n*Note: To enable active Gemini natural responses and full AI reasoning, please supply your `GEMINI_API_KEY` in the `.env` file.*"
            else:
                response_text = "**[Offline Fallback Mode]**\n\nI am running locally without an API Key. I couldn't find a direct FAQ match. Try asking about *'EMD'*, *'Physical Possession'*, or *'How to participate in an auction'*. Once you add your `GEMINI_API_KEY`, I can answer absolutely any question dynamically!"
                
        # Execute Offline DB search
        else:
            print("Offline Fallback: Routing to Properties Database...")
            
            # Determine if a location was specified
            location_match = None
            known_locations = ["thane", "kalyan", "bandra", "andheri", "borivali", "pune", "bangalore", "lucknow", "mumbai"]
            for loc in known_locations:
                if loc in clean_q:
                    location_match = loc.capitalize()
                    break
            
            # Step 1: Location Elicitation
            if not location_match:
                return {
                    "response_text": "**[Offline Fallback Mode: Parameter Elicitation]**\n\nI would be happy to help you find that! **Which city or locality are you looking in?** (e.g., Mumbai, Thane, Bangalore, Lucknow)",
                    "tool_called": "none",
                    "tool_data": None
                }
                
            # Step 2: Budget Elicitation
            budget_keywords = ["lakh", "crore", "budget", "under", "price", "below", "above", "cost", "range", " lakhs", " crores"]
            has_budget = any(kw in clean_q for kw in budget_keywords)
            if not has_budget:
                return {
                    "response_text": f"**[Offline Fallback Mode: Parameter Elicitation]**\n\nGot it, **{location_match}**. What is your approximate **budget range** for the property (e.g., under 50 Lakhs, 1 to 2 Crores)?",
                    "tool_called": "none",
                    "tool_data": None
                }
            
            # Simple query synthesis once both are present
            sql = f"SELECT * FROM properties WHERE location LIKE '%{location_match}%' "
            
            # Set budget filter if mentioned
            if "50" in clean_q or "fifty" in clean_q:
                sql += "AND reserve_price <= 5000000 "
            elif "crore" in clean_q or "cr" in clean_q:
                sql += "AND reserve_price >= 10000000 "
                
            if "trending" in clean_q:
                sql += "ORDER BY trending_score DESC "
            else:
                sql += "ORDER BY id ASC "
            sql += "LIMIT 5"
            
            result = self.db.execute_query(sql)
            if result["success"] and result["data"]:
                tool_called = "properties_db"
                tool_data = result["data"]
                
                rows_str = ""
                for row in result["data"]:
                    rows_str += f"- **{row['property_type']}** in {row['location']} | Reserve Price: ₹{row['reserve_price']:,.2f} | Status: *{row['possession_status']}*\n"
                
                response_text = f"**[Offline Fallback Mode]**\n\nHere are some listings I found matching **{location_match}** in our database:\n\n{rows_str}\n\n*Note: Supply your `GEMINI_API_KEY` in the `.env` file to unlock standard AI Text-to-SQL searches, dynamic dialogue, and full-fledged reasoning!*"
            else:
                response_text = f"**[Offline Fallback Mode]**\n\nI tried searching the properties database for **{location_match}**, but found no results. Try looking for 'Mumbai' or 'Thane'."
                
        if error_msg:
            print(f"Note: Fallback triggered due to API error: {error_msg}")
            
        return {
            "response_text": response_text,
            "tool_called": tool_called,
            "tool_data": tool_data
        }
