"use strict";

const API_URL = "https://enterprise-it-copilot-ct2e.onrender.com";

let accessToken = null;
let currentUser = null;
let authBusy = false;

const $ = (id) => document.getElementById(id);

function showMessage(message, type = "error") {
    $("auth-message").textContent = message;
    $("auth-message").className = type;
}

function showTab(tab) {
    const login = tab === "login";

    $("login-form").hidden = !login;
    $("register-form").hidden = login;

    $("login-tab").classList.toggle("active", login);
    $("register-tab").classList.toggle("active", !login);

    showMessage("");
}

function setAuthBusy(busy) {
    authBusy = busy;
    $("login-tab").disabled = busy;
    $("register-tab").disabled = busy;
}

$("login-tab").addEventListener("click", () => {
    if (!authBusy) showTab("login");
});

$("register-tab").addEventListener("click", () => {
    if (!authBusy) showTab("register");
});

async function apiRequest(path, options = {}) {
    const requestToken = accessToken;

    const headers = {
        ...(options.headers || {})
    };

    if (options.body && !(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
    }

    if (accessToken) {
        headers["Authorization"] = `Bearer ${accessToken}`;
    }

    let response;

    try {
        response = await fetch(`${API_URL}${path}`, {
            ...options,
            headers
        });
    } catch {
        throw new Error(
            "Cannot connect to the backend server."
        );
    }

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {

        if (response.status === 401 && requestToken && accessToken === requestToken) {
            logout();
        }

        if (response.status === 429) {
            throw new Error(
                data.detail || "Request limit reached. Please try again later."
            );
        }

        const detail = data.detail;

        const message = Array.isArray(detail)
            ? detail.map(item => item.msg).join("; ")
            : detail;

        throw new Error(
            message || `Request failed (${response.status})`
        );
    }

    return data;
}

function showWorkspace(user) {

    currentUser = user;

    $("auth-screen").hidden = true;
    $("workspace").hidden = false;

    $("welcome-message").textContent =
        `Welcome, ${user.full_name}`;

    $("user-email").textContent = user.email;

    const admin = user.role === "admin";

    $("user-role").textContent = admin
        ? "Administrator"
        : "Employee";

    $("employee-panel").hidden = admin;
    $("admin-panel").hidden = !admin;

    $("workspace-description").textContent = admin
        ? "Manage enterprise IT support operations."
        : "Access your personal IT support workspace.";
}

$("login-form").addEventListener("submit", async (event) => {

    event.preventDefault();

    if (authBusy) return;

    const button = event.target.querySelector(
        'button[type="submit"]'
    );

    setAuthBusy(true);
    button.disabled = true;
    button.textContent = "Signing in...";

    showMessage("");

    try {

        const data = await apiRequest("/auth/login", {
            method: "POST",
            body: JSON.stringify({
                email: $("login-email").value.trim(),
                password: $("login-password").value
            })
        });

        accessToken = data.access_token;

        const user = await apiRequest("/auth/me");

        event.target.reset();

        showWorkspace(user);

    } catch (error) {

        accessToken = null;
        currentUser = null;

        showMessage(error.message);

    } finally {

        setAuthBusy(false);
        button.disabled = false;
        button.textContent = "Sign in securely";

    }
});

$("register-form").addEventListener(
    "submit",
    async (event) => {

        event.preventDefault();

        if (authBusy) return;

        const button = event.target.querySelector(
            'button[type="submit"]'
        );

        setAuthBusy(true);
        button.disabled = true;
        button.textContent = "Creating account...";

        showMessage("");

        try {

            await apiRequest("/auth/register", {
                method: "POST",
                body: JSON.stringify({
                    full_name: $("register-name").value.trim(),
                    email: $("register-email").value.trim(),
                    password: $("register-password").value,
                    registration_code:
                        $("registration-code").value
                })
            });

            const email = $("register-email").value;

            event.target.reset();

            showTab("login");

            $("login-email").value = email;

            showMessage(
                "Account created. Please sign in.",
                "success"
            );

        } catch (error) {

            showMessage(error.message);

        } finally {

            setAuthBusy(false);
            button.disabled = false;
            button.textContent = "Create account";

        }
    }
);

function logout() {

    accessToken = null;
    currentUser = null;

    $("workspace").hidden = true;
    $("employee-panel").hidden = true;
    $("admin-panel").hidden = true;

    $("welcome-message").textContent = "";
    $("user-email").textContent = "";
    $("user-role").textContent = "";
    $("workspace-description").textContent = "";

    $("auth-screen").hidden = false;

    $("login-form").reset();
    $("register-form").reset();

    showTab("login");
}

$("logout-button").addEventListener("click", logout);


// Enterprise ticket management

let dashboardVersion = 0;

function makeElement(tag, text, className) {
    const element = document.createElement(tag);

    if (text !== undefined) {
        element.textContent = text;
    }

    if (className) {
        element.className = className;
    }

    return element;
}

function ticketMessage(message) {
    $("ticket-message").textContent = message;
}

async function loadDashboard() {

    if (!currentUser || !accessToken) return;

    const version = ++dashboardVersion;
    const user = currentUser;
    const admin = user.role === "admin";

    const valid = () =>
        version === dashboardVersion &&
        currentUser === user &&
        Boolean(accessToken);

    $("ticket-management").hidden = false;
    $("create-ticket-panel").hidden = admin;
    $("dashboard-stats").hidden = !admin;

    $("tickets-heading").textContent =
        admin ? "All Employee Tickets" : "My Tickets";

    $("ticket-list").replaceChildren();
    $("dashboard-stats").replaceChildren();

    ticketMessage("Loading tickets...");

    try {

        const tickets = await apiRequest("/tickets");

        if (!valid()) return;

        if (!Array.isArray(tickets)) {
            throw new Error("Unexpected ticket response.");
        }

        renderTickets(tickets, admin);

        ticketMessage(
            tickets.length === 0
                ? "No tickets found."
                : `${tickets.length} ticket(s) found.`
        );

        if (admin) {

            const stats = await apiRequest("/dashboard/stats");

            if (!valid()) return;

            renderStats(stats);
        }

    } catch (error) {

        if (valid()) ticketMessage(error.message);
    }
}

function renderStats(stats) {

    const container = $("dashboard-stats");

    container.replaceChildren();

    const items = [
        ["Total Tickets", stats.total_tickets],
        ["Open", stats.open_tickets],
        ["In Progress", stats.in_progress_tickets],
        ["Resolved", stats.resolved_tickets],
        ["Closed", stats.closed_tickets],
        ["Pending Reviews", stats.pending_reviews], ["Approved Reviews", stats.approved_reviews], ["Rejected Reviews", stats.rejected_reviews]
    ];

    for (const [label, value] of items) {

        const card = makeElement("div", undefined, "stat-card");

        card.append(
            makeElement("span", label),
            makeElement("strong", value ?? 0)
        );

        container.appendChild(card);
    }
}

function renderTickets(tickets, admin) {

    const container = $("ticket-list");

    container.replaceChildren();

    for (const ticket of tickets) {

        const card = makeElement(
            "article", undefined, "ticket-card"
        );

        card.append(
            makeElement("h3", `#${ticket.id} - ${ticket.title}`),
            makeElement("p", ticket.description),
            makeElement("span", ticket.status, "ticket-status"),
            makeElement("p", `Created: ${ticket.created_at || "-"}`)
        );

        if (admin) {

            const actions = makeElement(
                "div", undefined, "ticket-actions"
            );

            const select = document.createElement("select");

            select.setAttribute("aria-label", "Ticket status");

            for (const status of [
                "Open", "In Progress", "Resolved", "Closed"
            ]) {

                const option = makeElement("option", status);

                option.value = status;
                option.selected = status === ticket.status;

                select.appendChild(option);
            }

            const button = makeElement("button", "Update Status");

            button.type = "button";

            button.addEventListener("click", async () => {

                const user = currentUser;

                button.disabled = true;

                try {

                    await apiRequest(
                        `/tickets/${ticket.id}/status`,
                        {
                            method: "PATCH",
                            body: JSON.stringify({
                                status: select.value
                            })
                        }
                    );

                    if (currentUser === user) {
                        await loadDashboard();
                    }

                } catch (error) {

                    if (currentUser === user) {
                        ticketMessage(error.message);
                    }

                } finally {

                    button.disabled = false;
                }
            });

            actions.append(select, button);
            card.appendChild(actions);
            attachTicketAIReview(card, ticket);
        }

        container.appendChild(card);
    }
}

$("create-ticket-form").addEventListener(
    "submit",
    async (event) => {

        event.preventDefault();

        if (!currentUser || currentUser.role !== "employee") {
            return;
        }

        const user = currentUser;

        const button = event.target.querySelector(
            'button[type="submit"]'
        );

        if (button.disabled) return;

        const title = $("ticket-title").value.trim();
        const description = $("ticket-description").value.trim();

        if (!title || !description) {
            ticketMessage("Please enter the issue details.");
            return;
        }

        button.disabled = true;

        try {

            await apiRequest("/tickets", {
                method: "POST",
                body: JSON.stringify({
                    title,
                    description
                })
            });

            if (currentUser !== user) return;

            event.target.reset();

            await loadDashboard();

        } catch (error) {

            if (currentUser === user) {
                ticketMessage(error.message);
            }

        } finally {

            button.disabled = false;
        }
    }
);

$("refresh-tickets").addEventListener(
    "click", loadDashboard
);

const originalShowWorkspace = showWorkspace;

showWorkspace = function(user) {

    originalShowWorkspace(user);

    loadDashboard();
};

const originalLogout = logout;

$("logout-button").removeEventListener(
    "click", originalLogout
);

logout = function() {

    dashboardVersion++;

    $("ticket-management").hidden = true;
    $("ticket-list").replaceChildren();
    $("dashboard-stats").replaceChildren();
    $("create-ticket-form").reset();

    ticketMessage("");

    originalLogout();
};

$("logout-button").addEventListener("click", logout);


// Enterprise AI Assistant and Knowledge Base

let enterpriseAIMode = "general";
let enterpriseAIVersion = 0;

function resetEnterpriseAI() {
    enterpriseAIVersion++;
    $("enterprise-ai-messages").replaceChildren();
    $("enterprise-ai-question").value = "";
    $("enterprise-ai-status").textContent = "";
    $("enterprise-ai-send").disabled = false;
    $("enterprise-ai-send").textContent = "Ask AI";
}

function selectEnterpriseAIMode(mode) {
    resetEnterpriseAI();

    enterpriseAIMode = mode;
    const knowledge = mode === "knowledge";

    $("general-ai-mode").classList.toggle("active", !knowledge);
    $("knowledge-ai-mode").classList.toggle("active", knowledge);

    $("ai-mode-description").textContent = knowledge
        ? "Search enterprise documents with reference sources."
        : "Ask general IT troubleshooting questions.";

    $("enterprise-ai-question").placeholder = knowledge
        ? "Ask about company IT policies..."
        : "Ask about VPN, Outlook, Windows or other IT issues...";

    if (
        currentUser &&
        ["assistant", "knowledge"].includes(activeEnterpriseView)
    ) {
        activeEnterpriseView = knowledge
            ? "knowledge"
            : "assistant";

        applyEnterpriseView();
    }
}

function formatEnterpriseAnswer(answer) {
    let result = String(answer || "")
        .replace(/\r\n/g, "\n")
        .replace(/<br\s*\/?>/gi, "\n");

    result = result.replace(
        /((?:^[ \t]*\|[^\n]+\n?){2,})/gm,
        table => {
            const rows = table.trim().split("\n");

            const parse = row => row.trim()
                .replace(/^\||\|$/g, "")
                .split("|")
                .map(cell => cell.trim());

            const headers = parse(rows[0]);

            return rows.slice(1)
                .filter(row => !/^\|?[\s:|-]+\|?$/.test(row.trim()))
                .map(row => parse(row).map((cell, index) =>
                    `${headers[index] || "Column " + (index + 1)}: ${cell}`
                ).join("\n")).join("\n\n");
        }
    );

    return result
        .replace(/\*\*(.*?)\*\*/g, "$1")
        .replace(/^#{1,6}\s+/gm, "")
        .replace(/^```[^\n]*$/gm, "")
        .replace(/`([^`]+)`/g, "$1")
        .trim();
}

function addEnterpriseAIMessage(text, role, sources = []) {
    const container = $("enterprise-ai-messages");
    const message = document.createElement("div");

    message.className = `enterprise-ai-message ${role}`;

    const heading = document.createElement("strong");
    heading.textContent = role === "user"
        ? "You"
        : role === "error" ? "Error" : "IT Copilot";

    const content = document.createElement("div");
    content.textContent = text;

    message.append(heading, content);

    if (Array.isArray(sources) && sources.length) {
        const sourceBox = document.createElement("div");
        sourceBox.className = "enterprise-ai-sources";

        const title = document.createElement("strong");
        title.textContent = "Reference Sources";
        sourceBox.appendChild(title);

        for (const source of sources) {
            const item = document.createElement("div");
            item.textContent = `${source.filename} - Page ${source.page}`;
            sourceBox.appendChild(item);
        }

        message.appendChild(sourceBox);
    }

    container.appendChild(message);
    container.scrollTop = container.scrollHeight;
}

$("general-ai-mode").addEventListener("click",
    () => selectEnterpriseAIMode("general"));

$("knowledge-ai-mode").addEventListener("click",
    () => selectEnterpriseAIMode("knowledge"));

$("enterprise-ai-clear").addEventListener("click",
    resetEnterpriseAI);


$("enterprise-ai-question").addEventListener("keydown", event => {
    if (event.key !== "Enter" || event.shiftKey || event.isComposing) {
        return;
    }

    event.preventDefault();

    const question = $("enterprise-ai-question").value.trim();
    const button = $("enterprise-ai-send");

    if (question.length < 3 || button.disabled) return;

    $("enterprise-ai-form").requestSubmit(button);
});

$("enterprise-ai-form").addEventListener("submit", async event => {
    event.preventDefault();

    if (!currentUser || !accessToken) return;

    const question = $("enterprise-ai-question").value.trim();
    const button = $("enterprise-ai-send");

    if (question.length < 3 || button.disabled) return;

    const version = ++enterpriseAIVersion;
    const user = currentUser;
    const token = accessToken;

    const valid = () =>
        version === enterpriseAIVersion &&
        currentUser === user &&
        accessToken === token;

    const endpoint = enterpriseAIMode === "knowledge"
        ? "/rag/chat" : "/chat";

    addEnterpriseAIMessage(question, "user");

    $("enterprise-ai-question").value = "";
    button.disabled = true;
    button.textContent = "Thinking...";

    $("enterprise-ai-status").textContent = "Processing your question...";

    try {
        const result = await apiRequest(endpoint, {
            method: "POST",
            body: JSON.stringify({ question })
        });

        if (!valid()) return;

        if (!result.answer) {
            throw new Error("AI returned an empty answer.");
        }

        addEnterpriseAIMessage(
            formatEnterpriseAnswer(result.answer),
            "assistant",
            result.sources || []
        );

        $("enterprise-ai-status").textContent = "";

    } catch (error) {
        if (!valid()) return;

        addEnterpriseAIMessage(error.message, "error");

        $("enterprise-ai-status").textContent =
            "Unable to complete the request.";

    } finally {
        if (valid()) {
            button.disabled = false;
            button.textContent = "Ask AI";
        }
    }
});

const showWorkspaceBeforeAI = showWorkspace;

showWorkspace = function(user) {
    showWorkspaceBeforeAI(user);
    $("enterprise-ai-panel").hidden = false;
    selectEnterpriseAIMode("general");
};

const logoutBeforeAI = logout;

$("logout-button").removeEventListener("click", logoutBeforeAI);

logout = function() {
    resetEnterpriseAI();
    $("enterprise-ai-panel").hidden = true;
    logoutBeforeAI();
};

$("logout-button").addEventListener("click", logout);


// AI Ticket Analysis and Engineer Review

function attachTicketAIReview(card, ticket) {

    const panel = makeElement(
        "div", undefined, "ticket-ai-review"
    );

    const user = currentUser;
    const token = accessToken;

    const valid = () =>
        currentUser === user &&
        accessToken === token &&
        user?.role === "admin" &&
        panel.isConnected;

    let analysis = ticket.ai_analysis || null;

    if (typeof analysis === "string") {
        try {
            analysis = JSON.parse(analysis);
        } catch {
            analysis = null;
        }
    }

    let reviewStatus = ticket.review_status || "Pending";
    let reviewedBy = ticket.reviewed_by || "";
    let reviewNotes = ticket.review_notes || "";
    let busy = false;

    function renderReviewPanel() {

        panel.replaceChildren();

        panel.appendChild(
            makeElement("h4", "AI Ticket Analysis")
        );

        const message = makeElement(
            "p", "", "ticket-ai-message"
        );

        const analyzeButton = makeElement(
            "button",
            analysis ? "Run Analysis Again" : "Analyze with AI",
            "analyze-ticket-button"
        );

        analyzeButton.type = "button";
        analyzeButton.disabled = busy;

        analyzeButton.addEventListener("click", async () => {

            if (!valid() || busy) return;

            if (analysis && reviewStatus !== "Pending") {
                if (!window.confirm(
                    "Running analysis again will reset the existing engineer review. Continue?"
                )) return;
            }

            busy = true;
            analyzeButton.disabled = true;
            analyzeButton.textContent = "Analyzing...";
            message.textContent = "AI is analyzing this ticket...";

            panel.querySelectorAll("button").forEach(
                button => button.disabled = true
            );

            try {

                const result = await apiRequest(
                    `/tickets/${ticket.id}/analyze`,
                    { method: "POST" }
                );

                if (!valid()) return;

                analysis = result.ai_analysis;
                reviewStatus = result.review_status || "Pending";
                reviewedBy = "";
                reviewNotes = "";

                await loadDashboard();

            } catch (error) {

                if (valid()) {
                    message.textContent = error.message;
                }

            } finally {

                busy = false;

                if (valid()) {
                    analyzeButton.textContent = analysis
                        ? "Run Analysis Again"
                        : "Analyze with AI";

                    panel.querySelectorAll("button").forEach(
                        button => button.disabled = false
                    );
                }
            }
        });

        panel.appendChild(analyzeButton);

        if (analysis && typeof analysis === "object") {

            const details = makeElement(
                "div", undefined, "ticket-analysis-details"
            );

            const fields = [
                ["Category", analysis.category],
                ["Priority", analysis.priority],
                ["Summary", analysis.summary]
            ];

            for (const [label, value] of fields) {

                const row = makeElement("div");

                row.append(
                    makeElement("strong", `${label}: `),
                    makeElement("span", String(value ?? "-"))
                );

                details.appendChild(row);
            }

            details.appendChild(
                makeElement("h4", "Recommended Troubleshooting Steps")
            );

            const steps = analysis.troubleshooting_steps;

            if (Array.isArray(steps)) {

                const list = document.createElement("ol");

                for (const step of steps) {

                    const text = typeof step === "string"
                        ? step
                        : JSON.stringify(step);

                    list.appendChild(
                        makeElement("li", text)
                    );
                }

                details.appendChild(list);

            } else {

                details.appendChild(
                    makeElement("p", String(steps || "-"))
                );
            }

            details.appendChild(
                makeElement(
                    "p",
                    "AI-generated recommendation. Human engineer verification is required.",
                    "review-warning"
                )
            );

            panel.appendChild(details);

            const review = makeElement(
                "div", undefined, "engineer-review-panel"
            );

            review.appendChild(
                makeElement("h4", "Engineer Review")
            );

            const status = makeElement(
                "span",
                reviewStatus,
                "review-status"
            );

            status.dataset.status = reviewStatus.toLowerCase();

            review.appendChild(status);

            if (reviewedBy) {
                review.appendChild(
                    makeElement("p", `Reviewed by: ${reviewedBy}`)
                );
            }

            if (reviewNotes) {
                review.appendChild(
                    makeElement("p", `Review notes: ${reviewNotes}`)
                );
            }

            if (reviewStatus === "Pending") {

                const notes = document.createElement("textarea");

                notes.rows = 3;
                notes.maxLength = 2000;
                notes.placeholder = "Enter engineer review notes...";
                notes.setAttribute("aria-label", "Engineer review notes");

                review.appendChild(notes);

                const buttons = makeElement(
                    "div", undefined, "engineer-review-actions"
                );

                for (const decision of ["Approved", "Rejected"]) {

                    const button = makeElement(
                        "button",
                        decision === "Approved" ? "Approve" : "Reject",
                        decision === "Approved"
                            ? "approve-review"
                            : "reject-review"
                    );

                    button.type = "button";
                    button.disabled = busy;

                    button.addEventListener("click", async () => {

                        if (!valid() || busy) return;

                        const reviewText = notes.value.trim();

                        if (!reviewText) {
                            message.textContent =
                                "Please enter engineer review notes.";
                            notes.focus();
                            return;
                        }

                        busy = true;

                        panel.querySelectorAll("button").forEach(
                            item => item.disabled = true
                        );

                        message.textContent = "Saving engineer review...";

                        try {

                            const result = await apiRequest(
                                `/tickets/${ticket.id}/review`,
                                {
                                    method: "POST",
                                    body: JSON.stringify({
                                        decision,
                                        reviewed_by: user.full_name.slice(0, 100),
                                        notes: reviewText
                                    })
                                }
                            );

                            if (!valid()) return;

                            reviewStatus = result.review_status;
                            reviewedBy = result.reviewed_by;
                            reviewNotes = result.review_notes;

                            await loadDashboard();

                        } catch (error) {

                            if (valid()) {
                                message.textContent = error.message;
                            }

                        } finally {

                            busy = false;

                            if (valid()) {
                                panel.querySelectorAll("button").forEach(
                                    item => item.disabled = false
                                );
                            }
                        }
                    });

                    buttons.appendChild(button);
                }

                review.appendChild(buttons);
            }

            panel.appendChild(review);
        }

        panel.appendChild(message);
    }

    renderReviewPanel();
    card.appendChild(panel);
}


// Administrator Document Management

let documentVersion = 0;
let documentBusy = false;

function documentMessage(message, error = false) {
    const element = $("document-message");
    element.textContent = message;
    element.className = error ? "document-error" : "document-success";
}

function documentSessionValid(user, token) {
    return Boolean(
        user &&
        token &&
        currentUser === user &&
        accessToken === token &&
        user.role === "admin"
    );
}

function setDocumentBusy(busy) {

    documentBusy = busy;

    $("upload-document-button").disabled = busy;
    $("document-file").disabled = busy;
    $("refresh-documents").disabled = busy;

    $("document-list").querySelectorAll("button").forEach(
        button => button.disabled = busy
    );
}

async function loadDocuments() {

    const user = currentUser;
    const token = accessToken;

    if (!documentSessionValid(user, token)) return;

    const version = ++documentVersion;

    const valid = () =>
        documentSessionValid(user, token) &&
        version === documentVersion;

    documentMessage("Loading knowledge documents...");

    try {

        const documents = await apiRequest("/documents");

        if (!valid()) return;

        if (!Array.isArray(documents)) {
            throw new Error("Unexpected document response.");
        }

        renderDocuments(documents);

        documentMessage(
            documents.length
                ? "Knowledge Base is ready."
                : "No documents available."
        );

    } catch (error) {

        if (valid()) {
            documentMessage(error.message, true);
        }
    }
}

function renderDocuments(documents) {

    const container = $("document-list");

    container.replaceChildren();

    $("document-count").textContent =
        `${documents.length} document(s)`;

    for (const documentItem of documents) {

        const card = makeElement(
            "article", undefined, "knowledge-document-card"
        );

        const info = makeElement(
            "div", undefined, "knowledge-document-info"
        );

        const filename =
            documentItem.filename ||
            documentItem.name ||
            `Document ${documentItem.id}`;

        info.appendChild(
            makeElement("h4", filename)
        );

        const pages =
            documentItem.page_count ??
            documentItem.pages;

        const chunks =
            documentItem.chunk_count ??
            documentItem.chunks;

        const details = [
            `Document ID: ${documentItem.id}`
        ];

        if (typeof pages === "number") {
            details.push(`Pages: ${pages}`);
        }

        if (typeof chunks === "number") {
            details.push(`Chunks: ${chunks}`);
        }

        info.appendChild(
            makeElement("p", details.join(" | "))
        );

        const date =
            documentItem.created_at ||
            documentItem.uploaded_at;

        if (date) {
            info.appendChild(
                makeElement("p", `Added: ${date}`)
            );
        }

        info.appendChild(
            makeElement(
                "span",
                "Available in Knowledge Base",
                "document-indexed"
            )
        );

        const deleteButton = makeElement(
            "button", "Delete", "delete-document-button"
        );

        deleteButton.type = "button";
        deleteButton.disabled = documentBusy;

        deleteButton.addEventListener("click", async () => {

            const user = currentUser;
            const token = accessToken;

            const valid = () =>
                documentSessionValid(user, token);

            if (!valid() || documentBusy) return;

            if (!window.confirm(
                `Delete "${filename}" from the Knowledge Base? This will also remove its indexed content.`
            )) return;

            setDocumentBusy(true);

            documentMessage("Deleting document...");

            try {

                await apiRequest(
                    `/documents/${documentItem.id}`,
                    { method: "DELETE" }
                );

                if (!valid()) return;

                await loadDocuments();

                if (valid()) {
                    documentMessage("Document deleted successfully.");
                }

            } catch (error) {

                if (valid()) {
                    documentMessage(error.message, true);
                }

            } finally {

                if (valid()) {
                    setDocumentBusy(false);
                }
            }
        });

        card.append(info, deleteButton);

        container.appendChild(card);
    }
}

$("document-upload-form").addEventListener(
    "submit",
    async event => {

        event.preventDefault();

        const user = currentUser;
        const token = accessToken;

        const valid = () =>
            documentSessionValid(user, token);

        if (!valid() || documentBusy) return;

        const file = $("document-file").files[0];

        if (!file) {
            documentMessage("Select a PDF document.", true);
            return;
        }

        if (!file.name.toLowerCase().endsWith(".pdf")) {
            documentMessage("Only PDF files are supported.", true);
            return;
        }

        if (file.size > 5 * 1024 * 1024) {
            documentMessage("PDF exceeds 5 MB limit.", true);
            return;
        }

        if (file.size === 0) {
            documentMessage("The selected file is empty.", true);
            return;
        }

        const formData = new FormData();

        formData.append("file", file);

        const button = $("upload-document-button");

        setDocumentBusy(true);

        button.textContent = "Uploading and Indexing...";

        documentMessage(
            "Uploading PDF and extracting knowledge content..."
        );

        try {

            await apiRequest("/documents/upload", {
                method: "POST",
                body: formData
            });

            if (!valid()) return;

            $("document-upload-form").reset();

            await loadDocuments();

            if (valid()) {
                documentMessage(
                    "PDF uploaded and indexed successfully."
                );
            }

        } catch (error) {

            if (valid()) {
                documentMessage(error.message, true);
            }

        } finally {

            if (valid()) {

                setDocumentBusy(false);

                button.textContent =
                    "Upload and Index Document";
            }
        }
    }
);

$("refresh-documents").addEventListener("click", () => {
    if (!documentBusy) loadDocuments();
});

const showWorkspaceBeforeDocuments = showWorkspace;

showWorkspace = function(user) {

    showWorkspaceBeforeDocuments(user);

    const admin = user.role === "admin";

    $("document-management-panel").hidden = !admin;

    if (admin) {
        setDocumentBusy(false);
        loadDocuments();
    }
};

const logoutBeforeDocuments = logout;

$("logout-button").removeEventListener(
    "click", logoutBeforeDocuments
);

logout = function() {

    documentVersion++;

    $("document-management-panel").hidden = true;
    $("document-list").replaceChildren();
    $("document-upload-form").reset();
    $("document-count").textContent = "0 documents";

    $("upload-document-button").textContent =
        "Upload and Index Document";

    setDocumentBusy(false);

    documentMessage("");

    logoutBeforeDocuments();
};

$("logout-button").addEventListener("click", logout);


// Professional Enterprise Workspace Navigation

let activeEnterpriseView = "dashboard";

const workspaceViews = {
    dashboard: [
        "Dashboard",
        "Your enterprise IT support overview."
    ],
    assistant: [
        "AI Assistant",
        "Intelligent troubleshooting and technical guidance."
    ],
    knowledge: [
        "Knowledge Base",
        "Find answers from your enterprise documentation."
    ],
    tickets: [
        "Tickets",
        "Track and manage IT support requests."
    ],
    create: [
        "Create Ticket",
        "Submit a new IT support request."
    ],
    reviews: [
        "Engineer Reviews",
        "Review AI-generated troubleshooting recommendations."
    ],
    documents: [
        "Document Management",
        "Manage your enterprise knowledge documents."
    ]
};

function applyEnterpriseView() {

    if (!currentUser) return;

    const admin = currentUser.role === "admin";
    const view = activeEnterpriseView;

    $("dashboard-welcome").hidden = view !== "dashboard";

    $("employee-panel").hidden =
        admin || view !== "dashboard";

    $("admin-panel").hidden =
        !admin || view !== "dashboard";

    $("dashboard-stats").hidden =
        !admin || view !== "dashboard";

    $("enterprise-ai-panel").hidden =
        !["assistant", "knowledge"].includes(view);

    $("document-management-panel").hidden =
        !admin || view !== "documents";

    $("ticket-management").hidden =
        !["tickets", "create", "reviews"].includes(view);

    $("create-ticket-panel").hidden =
        admin || view !== "create";

    const ticketPanel = $("ticket-list").closest(".panel");

    ticketPanel.hidden =
        !["tickets", "reviews"].includes(view);

    $("tickets-heading").textContent =
        view === "reviews"
            ? "Engineer Review Queue"
            : admin ? "All Employee Tickets" : "My Tickets";

    $("ticket-list").querySelectorAll(".ticket-card")
        .forEach(card => {

            const reviewStatus =
                card.querySelector(".review-status");

            card.hidden =
                view === "reviews" && !reviewStatus;
        });

    const visibleCards = Array.from(
        $("ticket-list").querySelectorAll(".ticket-card")
    ).filter(card => !card.hidden);

    const currentMessage =
        $("ticket-message").textContent.trim();

    const countMessage =
        currentMessage === "No tickets found." ||
        /^\d+ (?:analyzed ticket\(s\)|ticket\(s\) found\.)$/
            .test(currentMessage);

    if (countMessage) {
        if (view === "reviews") {
            ticketMessage(
                `${visibleCards.length} analyzed ticket(s)`
            );
        } else if (view === "tickets") {
            ticketMessage(
                visibleCards.length === 0
                    ? "No tickets found."
                    : `${visibleCards.length} ticket(s) found.`
            );
        }
    }

    $("workspace-page-title").textContent =
        workspaceViews[view][0];

    $("workspace-page-subtitle").textContent =
        workspaceViews[view][1];

    document.querySelectorAll(
        "#enterprise-navigation button[data-view]"
    ).forEach(button => {

        const selected = button.dataset.view === view;

        button.classList.toggle("active", selected);

        if (selected) {
            button.setAttribute("aria-current", "page");
        } else {
            button.removeAttribute("aria-current");
        }
    });
}

function navigateEnterprise(view) {

    if (!currentUser || !workspaceViews[view]) return;

    const admin = currentUser.role === "admin";

    if (!admin && ["reviews", "documents"].includes(view)) {
        return;
    }

    if (admin && view === "create") return;

    activeEnterpriseView = view;

    if (view === "assistant" &&
        enterpriseAIMode !== "general") {
        selectEnterpriseAIMode("general");
    }

    if (view === "knowledge" &&
        enterpriseAIMode !== "knowledge") {
        selectEnterpriseAIMode("knowledge");
    }

    applyEnterpriseView();

    window.scrollTo(0, 0);
}

document.querySelectorAll(
    "#enterprise-navigation button[data-view]"
).forEach(button => {

    button.addEventListener("click", () => {
        navigateEnterprise(button.dataset.view);
    });
});

// Preserve existing ticket and statistics loading.

const loadDashboardBeforeNavigation = loadDashboard;

loadDashboard = async function() {

    const user = currentUser;
    const token = accessToken;

    const pending = loadDashboardBeforeNavigation();

    if (user && currentUser === user &&
        accessToken === token) {
        applyEnterpriseView();
    }

    await pending;

    if (user && currentUser === user &&
        accessToken === token) {
        applyEnterpriseView();
    }
};

// Remove duplicate sources and internal filename hashes.

function cleanKnowledgeFilename(filename) {

    return String(filename || "Unknown document")
        .replace(/@[a-f0-9]{16}$/i, "");
}

const addAIMessageBeforeCleanup = addEnterpriseAIMessage;

addEnterpriseAIMessage = function(text, role, sources = []) {

    const seen = new Set();

    const cleanedSources = [];

    for (const source of Array.isArray(sources) ? sources : []) {

        const key =
            `${source.document_id ?? source.filename}:${source.page}`;

        if (seen.has(key)) continue;

        seen.add(key);

        cleanedSources.push({
            ...source,
            filename: cleanKnowledgeFilename(source.filename)
        });
    }

    addAIMessageBeforeCleanup(text, role, cleanedSources);

    const message = $("enterprise-ai-messages").lastElementChild;

    const heading = message?.querySelector(
        ".enterprise-ai-sources strong"
    );

    if (heading) {
        heading.textContent = "Retrieved Documents";
    }
};

const renderDocumentsBeforeCleanup = renderDocuments;

renderDocuments = function(documents) {

    renderDocumentsBeforeCleanup(documents);

    $("document-list").querySelectorAll("h4")
        .forEach(heading => {

            heading.textContent =
                cleanKnowledgeFilename(heading.textContent);
        });
};

// Configure role-specific navigation on login.

const showWorkspaceBeforeNavigation = showWorkspace;

showWorkspace = function(user) {

    activeEnterpriseView = "dashboard";

    showWorkspaceBeforeNavigation(user);

    const admin = user.role === "admin";

    $("nav-tickets").textContent =
        admin ? "All Tickets" : "My Tickets";

    $("nav-create").hidden = admin;
    $("nav-reviews").hidden = !admin;
    $("nav-documents").hidden = !admin;

    navigateEnterprise("dashboard");
};

const logoutBeforeNavigation = logout;

$("logout-button").removeEventListener(
    "click", logoutBeforeNavigation
);

logout = function() {

    activeEnterpriseView = "dashboard";

    logoutBeforeNavigation();
};

$("logout-button").addEventListener("click", logout);
