# AI Game Master (Milestone 1)

This first milestone adds a hybrid fantasy Game Master that uses the signed-in player's real productivity and RPG data to personalize a persistent conversation.

## What is included

- A dedicated `/game-master` page linked from the dashboard.
- A `/game-master/chat` JSON endpoint protected by Flask-Login.
- User-owned campaign and message tables.
- A context builder that reads the player's character, active quests, recent completions/failures, equipped gear, and 14-day productivity summary.
- An OpenRouter service using `openai/gpt-oss-20b` by default.
- A prompt that connects real-world goals to fantasy campaign framing and explicitly prevents the model from claiming it has changed quests, XP, gold, or inventory.

## Configuration

The project already uses an OpenRouter API key for AI features. Ensure the root `.env` file contains:

```env
OPENROUTER_API_KEY=your_openrouter_api_key
OPENROUTER_MODEL=openai/gpt-oss-20b
```

`OPENROUTER_MODEL` is optional. If omitted, the Game Master uses `openai/gpt-oss-20b`.

Do not commit `.env` or API keys.

## Create the new database tables

The new tables are:

- `game_master_campaigns`
- `game_master_messages`

From the project root, with the virtual environment activated, run:

```bash
flask --app app init-game-master-db
```

This command calls SQLAlchemy `create_all()`. It creates missing tables without altering existing tables. If your deployment uses a managed database, run the command against the intended database environment.

## Run and try it

Start the Flask application as usual, sign in, and select **AI Game Master** from the dashboard. Send a real-world goal or ask for help prioritizing current quests.

The first successful message creates a campaign for that user. Conversations are stored per user and campaign.

## Current limitations (intentional for Milestone 1)

- The AI can discuss and suggest quests, but it does not create, complete, or delete them.
- It cannot award XP, gold, equipment, or levels.
- Campaign summaries and chapter progression are not automated yet.
- Each request includes a bounded recent conversation window and a fresh snapshot of player data.
- The browser renders AI responses as text; it does not interpret model output as HTML.

These limits keep persistent game changes under backend control. Quest creation, validated reward proposals, and campaign progression will be separate later milestones.
