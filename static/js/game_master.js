(() => {
    const form = document.getElementById("gmChatForm");
    const input = document.getElementById("gmInput");
    const send = document.getElementById("gmSend");
    const messages = document.getElementById("gmMessages");
    const campaignTitle = document.getElementById("campaignTitle");
    const campaignSubtitle = document.getElementById("campaignSubtitle");
    const campaignObjective = document.getElementById("campaignObjective");
    const campaignChapter = document.getElementById("campaignChapter");
    const generateQuestsButton = document.getElementById("generateQuestsButton");
    const questSuggestions = document.getElementById("gmQuestSuggestions");
    const questStatus = document.getElementById("gmQuestStatus");
    let campaignId = window.GAME_MASTER_CONFIG.campaignId;
    const currentLocation = document.getElementById("gmCurrentLocation");
    const locationsContainer = document.getElementById("gmLocations");
    const worldChapter = document.getElementById("gmWorldChapter");
    const worldStatus = document.getElementById("gmWorldStatus");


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

    function renderWorld(world) {
        if (worldChapter) worldChapter.textContent = "CHAPTER " + world.current_chapter;

        currentLocation.replaceChildren();
        if (world.current_location) {
            const tag = document.createElement("span");
            tag.className = "gm-current-tag";
            tag.textContent = "CURRENT LOCATION";
            const title = document.createElement("h3");
            title.textContent = world.current_location.name;
            const description = document.createElement("p");
            description.textContent = world.current_location.description;
            currentLocation.append(tag, title, description);
        } else {
            const empty = document.createElement("p");
            empty.className = "gm-world-empty";
            empty.textContent = "Your campaign does not have a current location yet.";
            currentLocation.appendChild(empty);
        }

        locationsContainer.replaceChildren();
        (world.locations || []).forEach(location => {
            const card = document.createElement("article");
            card.className = "gm-location-card" + (location.status === "locked" ? " is-locked" : "");
            const title = document.createElement("h3");
            title.textContent = (location.status === "locked" ? "🔒 " : "📍 ") + location.name;
            const description = document.createElement("p");
            description.textContent = location.description;
            const meta = document.createElement("span");
            meta.className = "gm-location-meta";
            meta.textContent = location.is_current ? "Current location" :
                (location.status === "locked" ? "Locked · Chapter " : "Discovered · Chapter ") +
                location.chapter_number;
            card.append(title, description, meta);
            locationsContainer.appendChild(card);
        });

        if (!world.locations || world.locations.length === 0) {
            const empty = document.createElement("p");
            empty.className = "gm-world-empty";
            empty.textContent = "No locations have been discovered yet.";
            locationsContainer.appendChild(empty);
        }
    }

    async function loadWorld() {
        if (!campaignId) return;
        try {
            const url = new URL(window.GAME_MASTER_CONFIG.worldUrl, window.location.origin);
            url.searchParams.set("campaign_id", campaignId);
            const response = await fetch(url);
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Could not load the campaign world.");
            renderWorld(data);
            worldStatus.textContent = "";
        } catch (error) {
            worldStatus.textContent = error.message;
        }
    }

    function renderObjectives(data) {
        const chapterLabel = document.getElementById("gmObjectivesChapter");
        const container = document.getElementById("gmObjectives");
        if (chapterLabel) chapterLabel.textContent = "CHAPTER " + data.current_chapter;
        container.replaceChildren();

        (data.objectives || []).forEach(objective => {
            const card = document.createElement("article");
            card.className = "gm-objective-card" + (objective.status === "completed" ? " is-complete" : "");
            const top = document.createElement("div");
            top.className = "gm-objective-top";
            const type = document.createElement("span");
            type.className = "gm-objective-type";
            type.textContent = objective.type === "real_world" ? "REAL-WORLD" : "RPG";
            const progress = document.createElement("span");
            progress.className = "gm-objective-progress";
            progress.textContent = objective.completed_count + " / " + objective.required_count;
            top.append(type, progress);
            const title = document.createElement("h3");
            title.textContent = objective.title;
            const description = document.createElement("p");
            description.textContent = objective.description;
            const track = document.createElement("div");
            track.className = "gm-objective-track";
            const fill = document.createElement("div");
            fill.className = "gm-objective-fill";
            fill.style.width = Math.min(100, objective.completed_count / Math.max(1, objective.required_count) * 100) + "%";
            track.appendChild(fill);
            card.append(top, title, description, track);
            container.appendChild(card);
        });

        if (!data.objectives || data.objectives.length === 0) {
            const empty = document.createElement("p");
            empty.className = "gm-objective-empty";
            empty.textContent = "No objectives have been created for this chapter yet.";
            container.appendChild(empty);
        }
    }

    async function loadObjectives() {
        if (!campaignId) return;
        const status = document.getElementById("gmObjectivesStatus");
        try {
            const url = new URL(window.GAME_MASTER_CONFIG.objectivesUrl, window.location.origin);
            url.searchParams.set("campaign_id", campaignId);
            const response = await fetch(url);
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Could not load chapter objectives.");
            renderObjectives(data);
            status.textContent = "";
        } catch (error) {
            status.textContent = error.message;
        }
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
            if (data.current_chapter && campaignChapter) campaignChapter.textContent = data.current_chapter;
            await loadWorld();
            await loadObjectives();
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


    function renderQuestSuggestions(quests) {
        questSuggestions.replaceChildren();
        quests.forEach(quest => {
            const card = document.createElement("article");
            card.className = "gm-suggested-quest";
            const title = document.createElement("h3");
            title.textContent = quest.title;
            const description = document.createElement("p");
            description.textContent = quest.description;
            const details = document.createElement("div");
            details.className = "gm-suggested-quest-details";
            details.textContent = quest.difficulty + " · " + quest.category + " · Due in " + quest.relative_days + " day(s)";
            const accept = document.createElement("button");
            accept.type = "button";
            accept.className = "gm-accept-quest";
            accept.textContent = "Add to My Quests";
            accept.addEventListener("click", async () => {
                accept.disabled = true;
                accept.textContent = "Adding...";
                try {
                    const response = await fetch(window.GAME_MASTER_CONFIG.acceptQuestUrl, {
                        method: "POST",
                        headers: {"Content-Type": "application/json"},
                        body: JSON.stringify({campaign_id: campaignId, quest: quest})
                    });
                    const data = await response.json();
                    if (!response.ok) throw new Error(data.error || "Could not add this quest.");
                    accept.textContent = "Added to Dashboard ✓";
                    card.classList.add("gm-quest-accepted");
                    questStatus.textContent = data.message;
                    await loadObjectives();
                } catch (error) {
                    accept.disabled = false;
                    accept.textContent = "Try Again";
                    questStatus.textContent = error.message;
                }
            });
            card.append(title, description, details, accept);
            questSuggestions.appendChild(card);
        });
    }

    generateQuestsButton.addEventListener("click", async () => {
        if (!campaignId) {
            questStatus.textContent = "Start a campaign before generating side quests.";
            return;
        }
        generateQuestsButton.disabled = true;
        generateQuestsButton.textContent = "Generating...";
        questStatus.textContent = "The Game Master is planning your missions...";
        try {
            const response = await fetch(window.GAME_MASTER_CONFIG.generateQuestsUrl, {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({campaign_id: campaignId})
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Could not generate quests.");
            renderQuestSuggestions(data.quests || []);
            questStatus.textContent = "Choose which suggestions you want to add to your dashboard.";
        } catch (error) {
            questStatus.textContent = error.message;
        } finally {
            generateQuestsButton.disabled = false;
            generateQuestsButton.textContent = "Generate Side Quests";
        }
    });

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
    loadWorld();
    loadObjectives();
})();
