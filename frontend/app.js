// BidBot Frontend Controller - Modern Dynamic Logic

document.addEventListener("DOMContentLoaded", () => {
    // API endpoint base path
    const API_BASE = window.location.origin;

    // Chat elements
    const messagesContainer = document.getElementById("messages-container");
    const chatForm = document.getElementById("chat-form");
    const chatInput = document.getElementById("chat-input");
    const typingIndicator = document.getElementById("typing-indicator");
    const clearChatBtn = document.getElementById("clear-chat-btn");

    // Status elements
    const dbIndicator = document.getElementById("db-indicator");
    const dbTypeBadge = document.getElementById("db-type-badge");
    const dbRecordsText = document.getElementById("db-records-text");

    const faqIndicator = document.getElementById("faq-indicator");
    const faqTypeBadge = document.getElementById("faq-type-badge");
    const faqRecordsText = document.getElementById("faq-records-text");

    const apiIndicator = document.getElementById("api-indicator");
    const apiStateBadge = document.getElementById("api-state-badge");
    const apiMsgText = document.getElementById("api-msg-text");
    const agentModeBadge = document.getElementById("agent-mode-badge");

    // Modal elements
    const settingsModal = document.getElementById("settings-modal");
    const openSettingsBtn = document.getElementById("open-settings-btn");
    const closeSettingsBtn = document.getElementById("close-settings-btn");
    const configForm = document.getElementById("config-form");
    const mysqlToggle = document.getElementById("cfg-use-mysql");
    const mysqlCredentialsSection = document.getElementById("mysql-credentials-section");
    const reindexFaqsBtn = document.getElementById("reindex-faqs-btn");

    // Chat History state
    let chatHistory = [];

    // Initialize UI on load
    refreshStatus();

    // Event listeners for Settings Modal
    openSettingsBtn.addEventListener("click", () => {
        // Load current configs from status API to populate form
        fetch(`${API_BASE}/api/status`)
            .then(res => res.json())
            .then(data => {
                // Set MySQL toggle
                const isMySQL = data.database.db_type === "MySQL";
                mysqlToggle.checked = isMySQL;
                if (isMySQL) {
                    mysqlCredentialsSection.classList.add("visible");
                } else {
                    mysqlCredentialsSection.classList.remove("visible");
                }
            })
            .catch(err => console.error("Error fetching configs:", err));
            
        settingsModal.classList.remove("hidden");
    });

    closeSettingsBtn.addEventListener("click", () => {
        settingsModal.classList.add("hidden");
    });

    // Close modal on background click
    settingsModal.addEventListener("click", (e) => {
        if (e.target === settingsModal) {
            settingsModal.classList.add("hidden");
        }
    });

    // Toggle MySQL Credentials Section
    mysqlToggle.addEventListener("change", () => {
        if (mysqlToggle.checked) {
            mysqlCredentialsSection.classList.add("visible");
        } else {
            mysqlCredentialsSection.classList.remove("visible");
        }
    });

    // Submit Configuration Form
    configForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        
        const saveBtn = document.getElementById("save-config-btn");
        const originalText = saveBtn.innerHTML;
        saveBtn.disabled = true;
        saveBtn.innerHTML = `<i data-lucide="loader" class="spin"></i> Saving...`;
        lucide.createIcons();

        const configPayload = {
            gemini_api_key: document.getElementById("cfg-api-key").value,
            use_mysql: mysqlToggle.checked,
            mysql_host: document.getElementById("cfg-db-host").value || "localhost",
            mysql_port: parseInt(document.getElementById("cfg-db-port").value) || 3306,
            mysql_user: document.getElementById("cfg-db-user").value || "",
            mysql_password: document.getElementById("cfg-db-pass").value || "",
            mysql_database: document.getElementById("cfg-db-name").value || ""
        };

        try {
            const response = await fetch(`${API_BASE}/api/save-config`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(configPayload)
            });

            if (!response.ok) throw new Error("Server failed to save configurations.");

            const data = await response.json();
            alert(data.message);
            
            // Re-render UI indicators
            updateUIIndicators(data.status);
            
            // Close modal
            settingsModal.classList.add("hidden");
        } catch (err) {
            console.error(err);
            alert(`Configuration error: ${err.message}`);
        } finally {
            saveBtn.disabled = false;
            saveBtn.innerHTML = originalText;
            lucide.createIcons();
        }
    });

    // Trigger FAQ index rebuild
    reindexFaqsBtn.addEventListener("click", async () => {
        const originalText = reindexFaqsBtn.innerHTML;
        reindexFaqsBtn.disabled = true;
        reindexFaqsBtn.innerHTML = `<i data-lucide="loader" class="spin"></i> Indexing...`;
        lucide.createIcons();

        try {
            const response = await fetch(`${API_BASE}/api/index-faqs`, { method: "POST" });
            if (!response.ok) throw new Error("Index request failed.");
            
            const data = await response.json();
            if (data.success) {
                alert("FAQ Excel sheet re-indexed and embeddings successfully recomputed!");
                // Update specific indicator
                updateUIIndicators({
                    database: null, // preserve current
                    faq_index: data.status,
                    gemini_api: null
                });
            } else {
                alert("FAQ indexing finished (Offline/Keyword fallback).");
            }
        } catch (err) {
            console.error(err);
            alert(`FAQ Indexing Error: ${err.message}`);
        } finally {
            reindexFaqsBtn.disabled = false;
            reindexFaqsBtn.innerHTML = originalText;
            lucide.createIcons();
        }
    });

    // Clear Chat
    clearChatBtn.addEventListener("click", () => {
        chatHistory = [];
        // Clear all except the first welcome message
        const welcome = messagesContainer.querySelector(".greeting-message");
        messagesContainer.innerHTML = "";
        if (welcome) messagesContainer.appendChild(welcome);
    });

    // Handle Quick Suggestions
    document.querySelectorAll(".suggest-btn").forEach(btn => {
        btn.addEventListener("click", () => {
            const query = btn.getAttribute("data-query");
            chatInput.value = query;
            chatForm.dispatchEvent(new Event("submit"));
        });
    });

    // Submit Chat Form
    chatForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const userText = chatInput.value.trim();
        if (!userText) return;

        // Clear input field
        chatInput.value = "";

        // Add user message to UI
        appendMessage("user", userText);

        // Track user message in history
        chatHistory.push({ role: "user", content: userText });

        // Scroll to bottom
        scrollToBottom();

        // Show typing indicator
        typingIndicator.classList.remove("hidden");
        scrollToBottom();

        try {
            const response = await fetch(`${API_BASE}/api/chat`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    message: userText,
                    history: chatHistory
                })
            });

            if (!response.ok) throw new Error("Failed to communicate with RAG agent.");

            const data = await response.json();
            
            // Add bot message to UI
            appendMessage("bot", data.response_text, data.tool_called, data.tool_data);
            
            // Track bot message in history
            chatHistory.push({ role: "model", content: data.response_text });
            
        } catch (err) {
            console.error(err);
            appendMessage("bot", `⚠️ **Error:** I encountered an issue retrieving that data. Reason: ${err.message}`);
        } finally {
            // Hide typing indicator
            typingIndicator.classList.add("hidden");
            scrollToBottom();
        }
    });

    // Refresh Engine status
    async function refreshStatus() {
        try {
            const response = await fetch(`${API_BASE}/api/status`);
            if (!response.ok) throw new Error();
            const data = await response.json();
            updateUIIndicators(data);
        } catch (err) {
            console.error("Failed to refresh system status.");
        }
    }

    // Update Status Indicators UI
    function updateUIIndicators(statusData) {
        if (!statusData) return;

        // DB Updates
        if (statusData.database) {
            const db = statusData.database;
            dbTypeBadge.textContent = db.db_type;
            dbRecordsText.textContent = `${db.record_count.toLocaleString()} properties found. ${db.status}`;
            
            dbIndicator.className = "status-indicator";
            if (db.db_type.includes("MySQL")) {
                dbIndicator.classList.add("green");
            } else if (db.db_type.includes("SQLite")) {
                dbIndicator.classList.add("green"); // SQLite is perfectly active locally
            } else {
                dbIndicator.classList.add("red");
            }
        }

        // FAQ Updates
        if (statusData.faq_index) {
            const faq = statusData.faq_index;
            faqTypeBadge.textContent = faq.index_type.includes("Gemini") ? "Semantic" : "Keyword";
            faqRecordsText.textContent = `${faq.faq_count} Q&As loaded. ${faq.index_status}`;
            
            faqIndicator.className = "status-indicator";
            if (faq.faq_count > 0) {
                faqIndicator.classList.add(faq.index_type.includes("Gemini") ? "green" : "yellow");
            } else {
                faqIndicator.classList.add("red");
            }
        }

        // API Updates
        if (statusData.gemini_api) {
            const api = statusData.gemini_api;
            apiStateBadge.textContent = api.key_configured ? "Dynamic Mode" : "Fallback Mode";
            apiMsgText.textContent = api.status;
            
            apiIndicator.className = "status-indicator";
            if (api.key_configured) {
                apiIndicator.classList.add("green");
                agentModeBadge.textContent = "AI Orchestrator Active";
                agentModeBadge.className = "agent-status green";
            } else {
                apiIndicator.classList.add("yellow");
                agentModeBadge.textContent = "Offline Fallback Mode";
                agentModeBadge.className = "agent-status yellow";
            }
        }
        
        lucide.createIcons();
    }

    // Append Chat Bubble Helper
    function appendMessage(role, text, toolCalled = "none", toolData = null) {
        const messageDiv = document.createElement("div");
        messageDiv.className = `message ${role}-message`;
        
        const contentDiv = document.createElement("div");
        contentDiv.className = "message-content";
        
        // Basic Markdown Parser (converts **bold**, *italics*, and lists)
        let formattedText = text
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/`([^`]+)`/g, '<code>$1</code>')
            .replace(/\n/g, '<br>');
            
        contentDiv.innerHTML = formattedText;

        // If bot returned specific FAQ Q&As
        if (role === "bot" && toolCalled === "faq_kb" && toolData && toolData.length > 0) {
            const bestMatch = toolData[0];
            const similarity = Math.round(bestMatch.similarity * 100);
            
            const sourceTag = document.createElement("div");
            sourceTag.className = "faq-source-tag";
            sourceTag.innerHTML = `
                <i data-lucide="shield-check"></i> 
                RAG FAQ verified (Similarity: ${similarity}%, Match: ${bestMatch.match_type})
            `;
            contentDiv.appendChild(sourceTag);
        }

        messageDiv.appendChild(contentDiv);
        messagesContainer.appendChild(messageDiv);

        // If bot returned properties list from tool, render carousel of cards!
        if (role === "bot" && toolCalled === "properties_db" && toolData && toolData.length > 0) {
            renderPropertiesCarousel(toolData);
        }

        lucide.createIcons();
        scrollToBottom();
    }

    // Render Property Carousel Helper
    function renderPropertiesCarousel(properties) {
        const carouselContainer = document.createElement("div");
        carouselContainer.className = "property-result-container";
        
        const header = document.createElement("div");
        header.className = "property-carousel-header";
        header.innerHTML = `<i data-lucide="home"></i> Database Match: ${properties.length} Listings Found`;
        carouselContainer.appendChild(header);

        const carousel = document.createElement("div");
        carousel.className = "property-carousel";

        properties.forEach(prop => {
            const card = document.createElement("div");
            card.className = "property-card";
            
            // Format price to Indian format (Lakhs/Crores)
            const price = prop.reserve_price;
            let formattedPrice = "";
            if (price >= 10000000) {
                formattedPrice = `₹${(price / 10000000).toFixed(2)} Cr`;
            } else {
                formattedPrice = `₹${(price / 100000).toFixed(2)} Lakhs`;
            }
            
            const emd = prop.emd_amount;
            let formattedEmd = "";
            if (emd >= 10000000) {
                formattedEmd = `₹${(emd / 10000000).toFixed(2)} Cr`;
            } else {
                formattedEmd = `₹${(emd / 100000).toFixed(2)} Lakhs`;
            }

            // Determine possession badge class
            let possessionClass = "no-possession";
            if (prop.possession_status === "Physical Possession") possessionClass = "physical";
            if (prop.possession_status === "Symbolic Possession") possessionClass = "symbolic";

            card.innerHTML = `
                <div class="property-card-glow"></div>
                <div class="property-type-tag">${prop.property_type}</div>
                <h4>${prop.borrower_name}</h4>
                <div class="property-location">
                    <i data-lucide="map-pin"></i> ${prop.location}
                </div>
                
                <div class="property-details-grid">
                    <div class="property-detail-item">
                        <span class="property-detail-label">Reserve Price</span>
                        <span class="property-detail-value price-accent">${formattedPrice}</span>
                    </div>
                    <div class="property-detail-item">
                        <span class="property-detail-label">EMD (10%)</span>
                        <span class="property-detail-value">${formattedEmd}</span>
                    </div>
                </div>

                <div class="property-badges">
                    <span class="badge ${possessionClass}">
                        <i data-lucide="key-round"></i> ${prop.possession_status}
                    </span>
                    ${prop.trending_score > 70 ? `
                        <span class="badge trending">
                            <i data-lucide="zap"></i> Trending #${prop.trending_score}
                        </span>
                    ` : ''}
                    <span class="badge" style="background-color:rgba(255,255,255,0.03); color:var(--text-secondary); border:1px solid rgba(255,255,255,0.06);">
                        <i data-lucide="calendar"></i> ${prop.auction_date}
                    </span>
                </div>
            `;
            carousel.appendChild(card);
        });

        carouselContainer.appendChild(carousel);
        messagesContainer.appendChild(carouselContainer);
    }

    // Scroll chat window to bottom
    function scrollToBottom() {
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
});
