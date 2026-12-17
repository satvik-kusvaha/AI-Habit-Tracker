(() => {
    const form = document.getElementById("gmChatForm");
    const input = document.getElementById("gmInput");
    const send = document.getElementById("gmSend");
    const messages = document.getElementById("gmMessages");
    const campaignTitle = document.getElementById("campaignTitle");
    const campaignSubtitle = document.getElementById("campaignSubtitle");
    const campaignObjective = document.getElementById("campaignObjective");
    let campaignId = window.GAME_MASTER_CONFIG.campaignId;

    function addMessage(role, content) {
        const article = document.createElement("article");
        article.className = "gm-message " + (role === "user" ? "gm-user" : "gm-assistant");
        const label = document.createElement("div");
        label.className = "gm-message-role";
        label.textContent = role === "user" ? "YOU" : "GAME MASTER";
        const body = document.createElement("div");
        body.className = "gm-message-content";
        body.textContent = content;
        article.append(label, body);
        messages.appendChild(article);
        messages.scrollTop = messages.scrollHeight;
        return article;
    }

    async function sendMessage() {
        const message = input.value.trim();
        if (!message || send.disabled) return;

        addMessage("user", message);
        input.value = "";
        send.disabled = true;
        send.querySelector("span:first-child").textContent = "Thinking...";
        const pending = addMessage("assistant", "The Game Master is considering your next move...");

        try {
            const response = await fetch(window.GAME_MASTER_CONFIG.chatUrl, {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({message, campaign_id: campaignId})
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "The message could not be sent.");

            pending.querySelector(".gm-message-content").textContent = data.assistant_message;
            campaignId = data.campaign_id;
            window.GAME_MASTER_CONFIG.campaignId = campaignId;
            if (data.campaign_title) campaignTitle.textContent = data.campaign_title;
            if (data.campaign_story_premise) campaignSubtitle.textContent = data.campaign_story_premise;
            if (data.campaign_objective) campaignObjective.textContent = "MAIN OBJECTIVE: " + data.campaign_objective;
        } catch (error) {
            pending.querySelector(".gm-message-content").textContent = error.message;
            input.value = message;
        } finally {
            send.disabled = false;
            send.querySelector("span:first-child").textContent = "Send";
            input.focus();
            messages.scrollTop = messages.scrollHeight;
        }
    }

    form.addEventListener("submit", event => {
        event.preventDefault();
        sendMessage();
    });

    input.addEventListener("keydown", event => {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            form.requestSubmit();
        }
    });

    messages.scrollTop = messages.scrollHeight;
})();
