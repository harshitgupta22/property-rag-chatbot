import os
import sqlite3
import pandas as pd
import random
from datetime import datetime, timedelta

def generate_faq_excel():
    print("Generating mock FAQ Excel file...")
    faqs = [
        {
            "Question": "What is EMD?",
            "Answer": "EMD stands for Earnest Money Deposit. It is a security deposit (typically 10% of the property's Reserve Price) that a bidder must pay to the bank to qualify for participating in the auction. If you win, it is adjusted against the purchase price. If you lose, it is refunded in full."
        },
        {
            "Question": "What is Physical Possession?",
            "Answer": "Physical Possession means the bank has taken actual, physical control of the property. The borrower or occupants have been legally evicted under court orders (Securitization Act Section 14). Buying a property with Physical Possession is highly recommended as the bank can hand over keys and immediate occupancy to the auction winner."
        },
        {
            "Question": "What is Symbolic Possession?",
            "Answer": "Symbolic Possession means the bank has taken legal/symbolic possession of the property under the SARFAESI Act, but the borrower or tenant might still be physically occupying it. The auction winner may need to take further legal steps (such as applying to the District Magistrate under Section 14) to obtain physical eviction and keys."
        },
        {
            "Question": "How does the auction process work?",
            "Answer": "The process generally follows these steps: 1. Identify a property and review its Sale Notice. 2. Inspect the property on designated visit dates. 3. Submit your KYC documents and pay the Earnest Money Deposit (EMD) before the submission deadline. 4. Receive login credentials for the online e-auction portal. 5. Participate in active bidding on the auction date. 6. If you are the highest bidder, pay 25% of the bid amount within 24 hours and the remaining 75% within 15 days."
        },
        {
            "Question": "What is the Reserve Price?",
            "Answer": "The Reserve Price is the minimum price set by the bank for the property. Bidding starts at this price, and the bank will not sell the property to anyone who bids lower than this threshold."
        },
        {
            "Question": "What happens if I win the auction?",
            "Answer": "Upon winning, you must deposit 25% of the final bid amount (inclusive of the EMD already paid) by the next working day. The balance 75% of the bid amount must be paid within 15 days from the date of confirmation of sale, or a mutually agreed extended timeline."
        },
        {
            "Question": "Can I inspect the property before bidding?",
            "Answer": "Yes, banks are legally required to allow prospective buyers to inspect the physical property. The specific date and time for inspection are detailed in the Sale Notice. We strongly recommend visiting the site and verifying the structural condition and occupancy details before bidding."
        },
        {
            "Question": "What is SARFAESI Act?",
            "Answer": "The Securitisation and Reconstruction of Financial Assets and Enforcement of Security Interest Act, 2002 (SARFAESI) is an Indian law that allows banks and financial institutions to auction residential or commercial properties of defaulting borrowers to recover their outstanding loans without court intervention."
        },
        {
            "Question": "What documents are needed to participate in the auction?",
            "Answer": "You need to submit: 1. A completed Bid Form. 2. A copy of your PAN Card. 3. Address Proof (Aadhar Card, Passport, or Electricity Bill). 4. Proof of EMD payment (Challan / RTGS receipt / DD). 5. Digital signature registration (sometimes required on specific portals)."
        },
        {
            "Question": "Is the bank auction property free from all legal encumbrances?",
            "Answer": "Bank properties are sold on an 'As is where is', 'As is what is', and 'Whatever there is' basis. While banks clear major outstanding charges, it is highly recommended to conduct an independent title search at the sub-registrar's office to check for any prior legal disputes, unpaid property taxes, or municipal dues."
        }
    ]
    
    df = pd.DataFrame(faqs)
    os.makedirs("data", exist_ok=True)
    file_path = os.path.join("data", "faqs.xlsx")
    df.to_excel(file_path, index=False)
    print(f"Mock FAQ Excel file generated at: {file_path}")

def generate_properties_db():
    print("Generating mock properties SQLite database...")
    os.makedirs("data", exist_ok=True)
    db_path = os.path.join("data", "properties.db")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS properties (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        borrower_name TEXT NOT NULL,
        property_type TEXT NOT NULL,
        location TEXT NOT NULL,
        reserve_price REAL NOT NULL,
        emd_amount REAL NOT NULL,
        auction_date TEXT NOT NULL,
        possession_status TEXT NOT NULL,
        trending_score INTEGER NOT NULL
    )
    """)
    
    # Generate 5,000 realistic properties
    borrowers = [
        "Sharma Steel Corp", "Rajesh Mehta & Sons", "Kapoor Builders Ltd", 
        "Priya Nair Enterprises", "Verma Textiles", "Gupta Food Products", 
        "Deshmukh Logistics", "Karan Johar Trading", "Singh & Associates", 
        "Roy Electronics", "Aditya Birla Dealers", "Patel Infra", 
        "Malhotra Hospitality", "Choudhury Metals", "Joshi Agro Foods"
    ]
    
    types = ["Residential Flat", "Commercial Shop", "Industrial Land", "Individual Villa", "Office Space"]
    
    locations = [
        "Andheri, Mumbai", "Bandra, Mumbai", "Borivali, Mumbai", "Thane, Mumbai Suburb", 
        "Kalyan, Mumbai Suburb", "Chembur, Mumbai", "Navi Mumbai, Mumbai", "Dadar, Mumbai", 
        "Kurla, Mumbai", "Malad, Mumbai", "Goregaon, Mumbai", "Powai, Mumbai",
        "Vashi, Navi Mumbai", "Mulund, Mumbai", "Kolkata, West Bengal", 
        "Sector 62, Noida", "Dwarka, Delhi", "Indiranagar, Bangalore", "Whitefield, Bangalore"
    ]
    
    possession_types = ["Physical Possession", "Symbolic Possession", "No Possession"]
    
    # Let's seed 5000 properties
    data_rows = []
    base_date = datetime.now()
    
    for i in range(5000):
        borrower = random.choice(borrowers)
        if random.random() > 0.6:
            borrower += f" (Loan Ref: {random.randint(10000, 99999)})"
            
        p_type = random.choice(types)
        loc = random.choice(locations)
        
        # Prices in INR. We will make Andheri and Bandra properties more expensive
        if "Bandra" in loc:
            reserve_price = random.randint(150, 450) * 100000 # 1.5 Cr to 4.5 Cr
        elif "Andheri" in loc or "Dadar" in loc or "Powai" in loc:
            reserve_price = random.randint(80, 250) * 100000  # 80 L to 2.5 Cr
        else:
            reserve_price = random.randint(25, 120) * 100000  # 25 L to 1.2 Cr
            
        emd_amount = reserve_price * 0.10 # EMD is 10%
        
        # Auction date within the next 45 days
        auction_dt = base_date + timedelta(days=random.randint(2, 45))
        auction_str = auction_dt.strftime("%Y-%m-%d")
        
        possession = random.choice(possession_types)
        trending = random.randint(5, 100)
        
        data_rows.append((borrower, p_type, loc, reserve_price, emd_amount, auction_str, possession, trending))
        
    cursor.executemany("""
    INSERT INTO properties (borrower_name, property_type, location, reserve_price, emd_amount, auction_date, possession_status, trending_score)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, data_rows)
    
    conn.commit()
    
    # Double check record count
    cursor.execute("SELECT COUNT(*) FROM properties")
    count = cursor.fetchone()[0]
    print(f"Properties database seeded successfully with {count} records in {db_path}.")
    conn.close()

if __name__ == "__main__":
    generate_faq_excel()
    generate_properties_db()
