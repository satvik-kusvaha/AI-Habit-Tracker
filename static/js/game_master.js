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
    const encountersContainer = document.getElementById("gmEncounters");
    const encounterLocationLabel = document.getElementById("gmEncounterLocation");
    const encounterStatus = document.getElementById("gmEncounterStatus");
    const generateEncountersButton = document.getElementById("gmGenerateEncounters");
    let selectedLocationId = null;
    let currentEncounterFilter = "all";
    let loadedEncounters = [];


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
            selectedLocationId = world.current_location.id;
            loadEncounters();
            const tag = document.createElement("span");
            tag.className = "gm-current-tag";
            tag.textContent = "CURRENT LOCATION · CHAPTER " + world.current_chapter;
            const environment = document.createElement("span");
            environment.className = "gm-location-environment";
            environment.textContent = String(world.current_location.location_type || "grassland").replace("_", " ").toUpperCase();
            const title = document.createElement("h3");
            title.textContent = world.current_location.name;
            const description = document.createElement("p");
            description.textContent = world.current_location.description;
            currentLocation.append(tag, environment, title, description);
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
            const environment = document.createElement("span");
            environment.className = "gm-location-environment";
            environment.textContent = String(location.location_type || "grassland").replace("_", " ").toUpperCase();
            const description = document.createElement("p");
            description.textContent = location.description;
            const meta = document.createElement("span");
            meta.className = "gm-location-meta";
            meta.textContent = location.is_safe_hub ? "Central adventure hub" :
                (location.is_current ? "Current area · Chapter " + location.chapter_number :
                (location.status === "locked" ? "Locked · Chapter " : "Discovered · Chapter ") +
                location.chapter_number);
            if (location.status !== "locked") {
                card.classList.add("is-selectable");
                if (location.id === selectedLocationId) card.classList.add("is-selected");
                card.tabIndex = 0;
                card.setAttribute("role", "button");
                card.setAttribute("aria-label", "View encounters at " + location.name);
                const selectLocation = () => {
                    selectedLocationId = location.id;
                    locationsContainer.querySelectorAll(".gm-location-card").forEach(item => item.classList.remove("is-selected"));
                    card.classList.add("is-selected");
                    loadEncounters();
                };
                card.addEventListener("click", selectLocation);
                card.addEventListener("keydown", event => {
                    if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        selectLocation();
                    }
                });
            }
            card.append(title, environment, description, meta);
            if (location.status !== "locked") {
                const travel = document.createElement("button");
                travel.type = "button";
                travel.className = "gm-location-travel";
                travel.textContent = location.is_current ? "CURRENT AREA" : "TRAVEL HERE";
                travel.disabled = Boolean(location.is_current);
                travel.addEventListener("click", async event => {
                    event.stopPropagation();
                    if (location.is_current) return;
                    travel.disabled = true;
                    travel.textContent = "TRAVELING...";
                    try {
                        const response = await fetch(window.GAME_MASTER_CONFIG.travelUrl, {
                            method: "POST",
                            headers: {"Content-Type": "application/json"},
                            body: JSON.stringify({location_id: location.id})
                        });
                        const result = await response.json();
                        if (!response.ok) throw new Error(result.error || "Could not travel to that location.");
                        window.location.href = window.GAME_MASTER_CONFIG.rpgUrl;
                    } catch (error) {
                        travel.disabled = false;
                        travel.textContent = "TRY AGAIN";
                        worldStatus.textContent = error.message;
                    }
                });
                card.appendChild(travel);
            }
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


    function renderEncounters(encounters) {
        loadedEncounters = encounters || [];
        encountersContainer.replaceChildren();
        const visible = loadedEncounters.filter(encounter =>
            currentEncounterFilter === "all" || encounter.type === currentEncounterFilter
        );
        visible.forEach(encounter => {
            const card = document.createElement("article");
            card.className = "gm-encounter-card gm-encounter-" + encounter.type +
                (encounter.status === "locked" ? " is-locked" : "");
            const top = document.createElement("div");
            top.className = "gm-encounter-card-top";
            const sprite = document.createElement("div");
            sprite.className = "gm-encounter-sprite";
            sprite.textContent = encounter.emoji || "❔";
            sprite.setAttribute("aria-hidden", "true");
            const identity = document.createElement("div");
            identity.className = "gm-encounter-identity";
            const name = document.createElement("h3");
            name.textContent = encounter.name;
            const type = document.createElement("span");
            const typeNames = {npc: "NPC", enemy: "REGULAR ENEMY", miniboss: "MINI-BOSS", boss: "CHAPTER BOSS"};
            type.textContent = typeNames[encounter.type] || encounter.type.toUpperCase();
            identity.append(name, type);
            top.append(sprite, identity);
            const status = document.createElement("span");
            status.className = "gm-encounter-status-tag status-" + encounter.status;
            status.textContent = encounter.status.toUpperCase();
            const description = document.createElement("p");
            description.textContent = encounter.description;
            card.append(top, status, description);
            if (encounter.type === "npc") {
                const disposition = document.createElement("span");
                disposition.className = "gm-encounter-disposition";
                disposition.textContent = (encounter.disposition || "neutral").toUpperCase() + " NPC";
                card.appendChild(disposition);
            }

            if (encounter.is_combatant) {
                const stats = document.createElement("div");
                stats.className = "gm-encounter-stats";
                stats.textContent = "LVL " + encounter.level + " · HP " + encounter.max_health +
                    " · ATK " + encounter.attack_power + " · DEF " + encounter.defense;
                card.appendChild(stats);

                const fightForm = document.createElement("form");
                fightForm.className = "gm-encounter-action";
                fightForm.method = "POST";
                fightForm.action = window.GAME_MASTER_CONFIG.battleUrl;
                const encounterInput = document.createElement("input");
                encounterInput.type = "hidden";
                encounterInput.name = "encounter_id";
                encounterInput.value = encounter.id;
                const fightButton = document.createElement("button");
                fightButton.type = "submit";
                fightButton.className = "gm-encounter-fight";
                const canReplay = encounter.is_repeatable && encounter.status === "defeated";
                fightButton.textContent = encounter.status === "locked" ? "Locked" :
                    (canReplay ? "Fight Again" : (encounter.status === "defeated" ? "Defeated" : "Fight"));
                fightButton.disabled = encounter.status === "locked" ||
                    (encounter.status === "defeated" && !encounter.is_repeatable);
                fightForm.append(encounterInput, fightButton);
                card.appendChild(fightForm);
            } else if (encounter.type === "npc") {
                const talkButton = document.createElement("button");
                talkButton.type = "button";
                talkButton.className = "gm-encounter-talk";
                talkButton.textContent = "Get advice";
                const conversation = document.createElement("div");
                conversation.className = "gm-npc-conversation";
                conversation.hidden = true;
                const relationship = document.createElement("div");
                relationship.className = "gm-npc-relationship";
                relationship.textContent = "Relationship: Stranger · 0/10";
                const opportunityButton = document.createElement("button");
                opportunityButton.type = "button";
                opportunityButton.className = "gm-npc-opportunity-button";
                opportunityButton.textContent = "View NPC questline";
                opportunityButton.hidden = true;
                const opportunityPanel = document.createElement("div");
                opportunityPanel.className = "gm-npc-opportunity";
                opportunityPanel.hidden = true;
                const advice = document.createElement("div");
                advice.className = "gm-npc-advice";
                advice.setAttribute("aria-live", "polite");
                advice.textContent = encounter.name + " can offer goal-focused advice and react to developments across your campaign.";
                const questionForm = document.createElement("form");
                questionForm.className = "gm-npc-question-form";
                const question = document.createElement("input");
                question.type = "text";
                question.maxLength = 500;
                question.placeholder = "Ask this NPC for advice...";
                question.setAttribute("aria-label", "Ask " + encounter.name + " for advice");
                const askButton = document.createElement("button");
                askButton.type = "submit";
                askButton.textContent = "Ask";
                questionForm.append(question, askButton);
                conversation.append(relationship, advice, opportunityButton, opportunityPanel, questionForm);
                let hasOpened = false;
                let hasReceivedAdvice = false;

                function renderRelationship(data) {
                    const score = Number.isFinite(Number(data.relationship_score))
                        ? Math.max(0, Math.min(10, Number(data.relationship_score))) : 0;
                    const level = data.relationship_level || "stranger";
                    const labels = {
                        stranger: "Stranger",
                        acquainted: "Acquainted",
                        trusted: "Trusted",
                        mentor: "Mentor"
                    };
                    relationship.textContent = "Relationship: " + (labels[level] || "Stranger") +
                        " · " + score + "/10";
                    opportunityButton.hidden = score < 3;
                    if (score >= 3 && !opportunityPanel.dataset.accepted) {
                        opportunityButton.textContent = "View NPC opportunity";
                    }
                }

                function renderOpportunity(quest, completedStages = 0) {
                    opportunityPanel.replaceChildren();
                    const progress = document.createElement("p");
                    progress.className = "gm-npc-opportunity-progress";
                    progress.textContent = Math.min(3, Math.max(0, Number(completedStages) || 0)) + " / 3 stages completed";
                    const title = document.createElement("strong");
                    title.textContent = quest.title;
                    const description = document.createElement("p");
                    description.textContent = quest.description;
                    const details = document.createElement("p");
                    details.className = "gm-npc-opportunity-details";
                    details.textContent = "Stage " + (quest.npc_questline_stage || 1) + " of 3 · " + quest.difficulty + " · " + quest.category + " · Due in " + quest.relative_days + " day(s)";
                    const accept = document.createElement("button");
                    accept.type = "button";
                    accept.textContent = "Add to my quests";
                    accept.addEventListener("click", async () => {
                        accept.disabled = true;
                        try {
                            const response = await fetch(window.GAME_MASTER_CONFIG.acceptQuestUrl, {
                                method: "POST",
                                headers: {"Content-Type": "application/json"},
                                body: JSON.stringify({campaign_id: window.GAME_MASTER_CONFIG.campaignId, quest})
                            });
                            const result = await response.json();
                            if (!response.ok) throw new Error(result.error || "Could not accept this opportunity.");
                            opportunityPanel.dataset.accepted = "true";
                            opportunityPanel.replaceChildren(document.createTextNode("Stage " + (result.npc_questline_stage || quest.npc_questline_stage || 1) + " added to your dashboard. Complete it to unlock the next stage."));
                            opportunityButton.textContent = "Quest accepted";
                            opportunityButton.disabled = true;
                        } catch (error) {
                            accept.disabled = false;
                            const errorText = document.createElement("p");
                            errorText.textContent = error.message;
                            opportunityPanel.appendChild(errorText);
                        }
                    });
                    opportunityPanel.append(progress, title, description, details, accept);
                    opportunityPanel.hidden = false;
                }

                opportunityButton.addEventListener("click", async () => {
                    opportunityButton.disabled = true;
                    opportunityButton.textContent = "Preparing...";
                    try {
                        const response = await fetch(window.GAME_MASTER_CONFIG.npcOpportunityUrl, {
                            method: "POST",
                            headers: {"Content-Type": "application/json"},
                            body: JSON.stringify({encounter_id: encounter.id})
                        });
                        const result = await response.json();
                        if (!response.ok) throw new Error(result.error || "Could not unlock an opportunity.");
                        if (result.completed) {
                            opportunityPanel.textContent = "Questline complete — you have finished all three stages for this NPC.";
                            opportunityPanel.hidden = false;
                            opportunityButton.textContent = "Questline completed";
                            opportunityButton.disabled = true;
                        } else if (result.accepted) {
                            opportunityPanel.dataset.accepted = "true";
                            opportunityPanel.textContent = "Complete stage " + result.stage + " in your dashboard to unlock the next stage.";
                            opportunityPanel.hidden = false;
                            opportunityButton.textContent = "Quest in progress";
                            opportunityButton.disabled = true;
                        } else {
                            renderOpportunity(result.opportunity, result.completed_stages || 0);
                            opportunityButton.textContent = "View NPC questline";
                        }
                    } catch (error) {
                        opportunityButton.textContent = error.message;
                        opportunityButton.disabled = false;
                    } finally {
                        opportunityButton.disabled = Boolean(opportunityPanel.dataset.accepted);
                    }
                });

                async function requestAdvice(message, showQuestion = false, isOpening = false) {
                    askButton.disabled = true;
                    talkButton.disabled = true;
                    askButton.textContent = "Thinking...";
                    advice.textContent = encounter.name + " is considering your goal, recent progress, and campaign events...";
                    try {
                        const response = await fetch(window.GAME_MASTER_CONFIG.npcInteractUrl, {
                            method: "POST",
                            headers: {"Content-Type": "application/json"},
                            body: JSON.stringify({encounter_id: encounter.id, message, is_opening: isOpening})
                        });
                        const data = await response.json();
                        if (!response.ok) throw new Error(data.error || "Could not reach this NPC.");
                        renderRelationship(data);
                        const memoryNote = document.createElement("p");
                        memoryNote.className = "gm-npc-memory-note";
                        if (Array.isArray(data.recognized_events) && data.recognized_events.length) {
                            memoryNote.textContent = "Remembering: " + data.recognized_events
                                .slice(0, 2).map(event => String(event).slice(0, 150)).join(" · ");
                        }
                        const entry = document.createElement("p");
                        entry.className = "gm-npc-advice-entry";
                        entry.textContent = encounter.name + ": " + data.reply;
                        if (!hasReceivedAdvice) {
                            advice.replaceChildren();
                            hasReceivedAdvice = true;
                        }
                        if (showQuestion) {
                            const playerEntry = document.createElement("p");
                            playerEntry.className = "gm-npc-player-entry";
                            playerEntry.textContent = "You: " + message;
                            advice.appendChild(playerEntry);
                        }
                        if (memoryNote.textContent) advice.appendChild(memoryNote);
                        advice.appendChild(entry);
                    } catch (error) {
                        advice.textContent = error.message;
                    } finally {
                        askButton.disabled = false;
                        talkButton.disabled = false;
                        askButton.textContent = "Ask";
                    }
                }

                talkButton.addEventListener("click", () => {
                    conversation.hidden = !conversation.hidden;
                    talkButton.textContent = conversation.hidden ? "Get advice" : "Close conversation";
                    if (!conversation.hidden && !hasOpened) {
                        hasOpened = true;
                        requestAdvice("Give me one practical piece of advice that will help me make progress toward my main goal, based on what you know about my recent progress.", false, true);
                    }
                });
                questionForm.addEventListener("submit", event => {
                    event.preventDefault();
                    const message = question.value.trim();
                    if (!message) return;
                    question.value = "";
                    requestAdvice(message, true);
                });
                card.append(talkButton, conversation);
            }
            encountersContainer.appendChild(card);
        });
        if (visible.length === 0) {
            const empty = document.createElement("p");
            empty.className = "gm-encounter-empty";
            empty.textContent = loadedEncounters.length
                ? "No encounters match this category."
                : "No encounters have been created here yet. Generate encounters to populate this location.";
            encountersContainer.appendChild(empty);
        }
    }

    async function loadEncounters() {
        if (!campaignId || !selectedLocationId) return;
        encounterLocationLabel.textContent = "Loading encounters...";
        try {
            const url = new URL(window.GAME_MASTER_CONFIG.encountersUrl, window.location.origin);
            url.searchParams.set("campaign_id", campaignId);
            url.searchParams.set("location_id", selectedLocationId);
            const response = await fetch(url);
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Could not load encounters.");
            encounterLocationLabel.textContent = data.location.is_safe_hub
                ? "The Crossroads is a safe hub. Adventure encounters live in discovered areas."
                : "Encounters at " + data.location.name;
            renderEncounters(data.encounters || []);
            generateEncountersButton.disabled = Boolean(data.location.is_safe_hub);
            generateEncountersButton.textContent = data.location.is_safe_hub
                ? "Safe Hub · No Encounters"
                : (data.generated ? "Refresh Encounters" : "Generate Encounters");
            encounterStatus.textContent = "";
        } catch (error) {
            encounterLocationLabel.textContent = "Encounter data unavailable.";
            encounterStatus.textContent = error.message;
            renderEncounters([]);
        }
    }

    generateEncountersButton.addEventListener("click", async () => {
        if (!campaignId || !selectedLocationId) {
            encounterStatus.textContent = "Start a campaign and select an unlocked location first.";
            return;
        }
        generateEncountersButton.disabled = true;
        generateEncountersButton.textContent = "Generating...";
        encounterStatus.textContent = "The Game Master is creating the people and creatures in this location...";
        try {
            const response = await fetch(window.GAME_MASTER_CONFIG.generateEncountersUrl, {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({campaign_id: campaignId, location_id: selectedLocationId})
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Could not generate encounters.");
            await loadEncounters();
            encounterStatus.textContent = data.message || "Encounters are ready.";
        } catch (error) {
            encounterStatus.textContent = error.message;
        } finally {
            generateEncountersButton.disabled = false;
        }
    });

    document.querySelectorAll(".gm-encounter-filter").forEach(button => {
        button.addEventListener("click", () => {
            currentEncounterFilter = button.dataset.filter;
            document.querySelectorAll(".gm-encounter-filter").forEach(item =>
                item.classList.toggle("is-active", item === button)
            );
            renderEncounters(loadedEncounters);
        });
    });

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
