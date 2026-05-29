import os
import sqlite3
import re
from dotenv import load_dotenv

# Try to import mysql connector if available
try:
    import mysql.connector
    MYSQL_AVAILABLE = True
except ImportError:
    MYSQL_AVAILABLE = False

load_dotenv()

class DatabaseManager:
    def __init__(self):
        self.use_mysql = os.getenv("USE_MYSQL", "false").lower() == "true"
        self.db_path = os.path.join(os.path.dirname(__file__), "data", "properties.db")
        
        # MySQL config
        self.mysql_host = os.getenv("MYSQL_HOST", "localhost")
        self.mysql_user = os.getenv("MYSQL_USER", "")
        self.mysql_password = os.getenv("MYSQL_PASSWORD", "")
        self.mysql_database = os.getenv("MYSQL_DATABASE", "")
        self.mysql_port = int(os.getenv("MYSQL_PORT", 3306))
        
        self.connection_status = "Not Initialized"
        self.db_type = "None"
        
        # Initialize connection checks
        self.test_connection()
        
    def test_connection(self):
        if self.use_mysql:
            if not MYSQL_AVAILABLE:
                print("MySQL connector is not installed! Falling back to local SQLite.")
                self.use_mysql = False
                self.db_type = "SQLite (Fallback)"
            else:
                try:
                    conn = mysql.connector.connect(
                        host=self.mysql_host,
                        user=self.mysql_user,
                        password=self.mysql_password,
                        database=self.mysql_database,
                        port=self.mysql_port,
                        connect_timeout=3
                    )
                    conn.close()
                    self.db_type = "MySQL"
                    self.connection_status = "Connected successfully to live MySQL Workbench"
                    print("Connected successfully to MySQL!")
                    return True
                except Exception as e:
                    print(f"Failed to connect to MySQL: {e}. Falling back to SQLite.")
                    self.use_mysql = False
                    self.db_type = "SQLite (Fallback due to MySQL error)"
        
        # SQLite check
        try:
            if not os.path.exists(self.db_path):
                # We will trigger the mock generator if the file doesn't exist
                print("SQLite properties database not found. Triggering mock seeding...")
                from mock_generator import generate_properties_db
                generate_properties_db()
                
            conn = sqlite3.connect(self.db_path)
            conn.close()
            self.db_type = "SQLite"
            self.connection_status = "Connected to local properties SQLite database"
            print("Connected successfully to local SQLite!")
            return True
        except Exception as e:
            self.connection_status = f"Database connection failed: {str(e)}"
            print(f"Database setup error: {e}")
            return False

    def get_connection(self):
        if self.use_mysql and MYSQL_AVAILABLE:
            return mysql.connector.connect(
                host=self.mysql_host,
                user=self.mysql_user,
                password=self.mysql_password,
                database=self.mysql_database,
                port=self.mysql_port
            )
        else:
            return sqlite3.connect(self.db_path)

    def execute_query(self, query: str):
        """
        Executes a query safely. Blocks modifying operations like INSERT, UPDATE, DELETE, etc.
        """
        # Lowercase clean query for validation
        clean_q = query.strip().lower()
        
        # Security validation: only allow SELECT
        if not clean_q.startswith("select"):
            return {
                "success": False,
                "error": "Security Error: Only read-only SELECT queries are allowed."
            }
            
        forbidden_keywords = ["insert", "update", "delete", "drop", "alter", "replace", "create", "truncate"]
        for keyword in forbidden_keywords:
            # Use regex to find whole-word matches of forbidden keywords to avoid false positives
            if re.search(r'\b' + keyword + r'\b', clean_q):
                return {
                    "success": False,
                    "error": f"Security Error: Modifying keyword '{keyword}' is forbidden."
                }
        
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute(query)
            
            # Retrieve column headers
            columns = [col[0] for col in cursor.description]
            
            rows = cursor.fetchall()
            
            # Convert rows to dictionaries
            results = []
            for row in rows:
                results.append(dict(zip(columns, row)))
                
            conn.close()
            return {
                "success": True,
                "db_type": self.db_type,
                "count": len(results),
                "columns": columns,
                "data": results[:15] # Cap at 15 to prevent huge response contexts, let the LLM know there are more
            }
        except Exception as e:
            return {
                "success": False,
                "error": f"Database Execution Error: {str(e)}"
            }

    def get_status(self):
        # Quick check of total properties in database
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM properties")
            count = cursor.fetchone()[0]
            conn.close()
        except Exception:
            count = 0
            
        return {
            "db_type": self.db_type,
            "status": self.connection_status,
            "record_count": count
        }
