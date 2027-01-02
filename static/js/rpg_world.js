(() => {
  const config = window.RPG_WORLD_CONFIG;
  const statusEl = document.getElementById("worldStatus");
  const loadingEl = document.getElementById("worldLoading");
  const locationChip = document.getElementById("worldLocationChip");
  const panel = document.getElementById("worldInteraction");
  const nameEl = document.getElementById("interactionName");
  const typeEl = document.getElementById("interactionType");
  const descriptionEl = document.getElementById("interactionDescription");
  const conversationEl = document.getElementById("interactionConversation");
  const form = document.getElementById("interactionForm");
  const input = document.getElementById("interactionInput");
  const actionsEl = document.getElementById("interactionActions");
  let gameScene = null;
  let selectedCharacter = null;
  let worldData = null;
  let currentLocationId = null;
  let conversationStarted = false;

  function setStatus(message) { statusEl.textContent = message; }
  const randomBattleForm = document.getElementById("worldRandomBattleForm");
  if (randomBattleForm) {
    randomBattleForm.addEventListener("submit", () => {
      const positionInput = document.getElementById("worldRandomBattleX");
      if (positionInput) positionInput.value = Math.round(gameScene?.player?.x || 230);
    });
  }
  function appendConversation(role, message) {
    const line = document.createElement("div");
    line.className = "world-chat-line " + (role === "user" ? "user" : "assistant");
    line.textContent = (role === "user" ? "YOU: " : "") + message;
    conversationEl.appendChild(line);
    conversationEl.scrollTop = conversationEl.scrollHeight;
  }
  function makeTransparentTexture(scene, key, imageKey) {
    const source = scene.textures.get(imageKey).getSourceImage();
    const canvas = document.createElement("canvas");
    canvas.width = source.width;
    canvas.height = source.height;
    const context = canvas.getContext("2d", { willReadFrequently: true });
    context.drawImage(source, 0, 0);
    const image = context.getImageData(0, 0, canvas.width, canvas.height);
    const pixels = image.data;
    const width = canvas.width, height = canvas.height;
    const visited = new Uint8Array(width * height);
    const queue = new Int32Array(width * height);
    let head = 0, tail = 0;
    const isBackground = index => {
      const p = index * 4;
      return pixels[p] > 225 && pixels[p + 1] > 225 && pixels[p + 2] > 225;
    };
    const add = index => {
      if (index < 0 || index >= width * height || visited[index] || !isBackground(index)) return;
      visited[index] = 1;
      queue[tail++] = index;
    };
    // Flood-fill only pale pixels connected to the image edges. This removes
    // the Paint canvas while preserving white details enclosed by the artwork.
    for (let x = 0; x < width; x++) { add(x); add((height - 1) * width + x); }
    for (let y = 0; y < height; y++) { add(y * width); add(y * width + width - 1); }
    while (head < tail) {
      const index = queue[head++];
      pixels[index * 4 + 3] = 0;
      const x = index % width;
      if (x > 0) add(index - 1);
      if (x < width - 1) add(index + 1);
      if (index >= width) add(index - width);
      if (index < width * (height - 1)) add(index + width);
    }
    context.putImageData(image, 0, 0);
    let minX = width, minY = height, maxX = -1, maxY = -1;
    for (let y = 0; y < height; y++) {
      for (let x = 0; x < width; x++) {
        if (pixels[(y * width + x) * 4 + 3] > 0) {
          minX = Math.min(minX, x); minY = Math.min(minY, y);
          maxX = Math.max(maxX, x); maxY = Math.max(maxY, y);
        }
      }
    }
    if (maxX >= minX && maxY >= minY) {
      const pad = 3;
      const cropX = Math.max(0, minX - pad), cropY = Math.max(0, minY - pad);
      const cropW = Math.min(width - cropX, maxX - minX + 1 + pad * 2);
      const cropH = Math.min(height - cropY, maxY - minY + 1 + pad * 2);
      const cropped = document.createElement("canvas");
      cropped.width = cropW; cropped.height = cropH;
      cropped.getContext("2d").drawImage(canvas, cropX, cropY, cropW, cropH, 0, 0, cropW, cropH);
      scene.textures.addCanvas(key, cropped);
    } else {
      scene.textures.addCanvas(key, canvas);
    }
  }
  function addVisibleEncounterCharacter(scene, entry, x, groundY) {
    let spriteKey;
    let spriteWidth = 76, spriteHeight = 94;
    if (entry.type === "npc") {
      const disposition = String(entry.npc_disposition || "friendly").toLowerCase();
      spriteKey = disposition === "hostile" ? "npc-hostile-clean" :
        disposition === "neutral" ? "npc-neutral-clean" : "npc-friendly-clean";
    } else if (entry.type === "boss") {
      spriteKey = "enemy-boss-clean"; spriteWidth = 150; spriteHeight = 170;
    } else if (entry.type === "miniboss") {
      spriteKey = "enemy-miniboss-clean"; spriteWidth = 112; spriteHeight = 132;
    } else {
      spriteKey = "enemy-regular-clean";
    }
    const sprite = scene.add.image(x, groundY - spriteHeight / 2 + 2, spriteKey)
      .setDisplaySize(spriteWidth, spriteHeight).setDepth(7);
    if (entry.status === "locked") sprite.setTint(0x888888);
    if (entry.status === "defeated") sprite.setAlpha(entry.is_repeatable ? 0.85 : 0.5);
    const typeLabel = entry.status === "locked" ? "LOCKED" :
      entry.status === "defeated" ? (entry.is_repeatable ? "DEFEATED · REPEATABLE" : "DEFEATED") :
      entry.type.toUpperCase();
    const label = scene.add.text(x, groundY - spriteHeight - 12, entry.name + "\\n" + typeLabel, {
      fontFamily:"Arial",fontSize:"13px",fontStyle:"bold",color:"#ffffff",
      stroke:"#172033",strokeThickness:4,align:"center"
    }).setOrigin(.5).setDepth(9);
    const character = {...entry, x, sprite, label};
    scene.characters.push(character);
    sprite.setInteractive({useHandCursor:true});
    sprite.on("pointerdown", () => showCharacter(character));
  }

  function startEncounterBattle(character) {
    const battleForm = document.createElement("form");
    battleForm.method = "POST";
    battleForm.action = config.battleUrl;
    const field = document.createElement("input");
    field.type = "hidden";
    field.name = "encounter_id";
    field.value = character.id;
    battleForm.appendChild(field);

    const positionField = document.createElement("input");
    positionField.type = "hidden";
    positionField.name = "world_x";
    positionField.value = Math.round(gameScene?.player?.x || 230);
    battleForm.appendChild(positionField);
    document.body.appendChild(battleForm);
    battleForm.submit();
  }

  function showCharacter(character) {
    selectedCharacter = character;
    conversationStarted = false;
    panel.hidden = false;
    nameEl.textContent = character.name;
    typeEl.textContent = character.type === "npc" ? "CAMPAIGN CHARACTER" : character.type.toUpperCase();
    descriptionEl.textContent = character.description || "A character in this part of the world.";
    conversationEl.replaceChildren();
    actionsEl.replaceChildren();
    form.hidden = character.type !== "npc" || character.is_combatant;
    if (character.is_combatant) {
      if (character.status === "locked") {
        appendConversation("assistant", "This encounter is locked. Progress through the current chapter to unlock it.");
        return;
      }
      if (character.status === "defeated" && !character.is_repeatable) {
        appendConversation("assistant", "This encounter has already been defeated.");
        return;
      }
      const fight = document.createElement("button");
      fight.type = "button";
      fight.textContent = character.status === "defeated" ? "Fight Again" : "Start Battle";
      fight.addEventListener("click", () => startEncounterBattle(character));
      actionsEl.appendChild(fight);
      appendConversation("assistant", "This encounter is ready for battle.");
    } else if (character.type === "npc") {
      appendConversation("assistant", character.dialogue || "Hello, traveler. What would you like to discuss?");
      if (!conversationStarted) requestNpcAdvice("Give me one practical piece of advice that will help me make progress toward my main goal.", true);
    } else {
      form.hidden = true;
      if (character.type === "portal") {
        appendConversation("assistant", "This portal leads to " + character.destination.name + ".");
        const travelButton = document.createElement("button");
        travelButton.type = "button";
        travelButton.textContent = "Travel to " + character.destination.name;
        travelButton.addEventListener("click", () => travelToLocation(character.destination.id, travelButton));
        actionsEl.appendChild(travelButton);
      }
      if (character.type === "shop") {
        [["Open Weapon Inventory", config.weaponInventoryUrl], ["Open Armor Inventory", config.armorInventoryUrl]].forEach(([label, href]) => {
          const link = document.createElement("a");
          link.className = "world-shortcut";
          link.href = href;
          link.textContent = label;
          actionsEl.appendChild(link);
        });
      }
    }
  }
  async function travelToLocation(locationId, button) {
    button.disabled = true;
    button.textContent = "Traveling...";
    try {
      const response = await fetch(config.travelUrl, {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({location_id: locationId})
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "Travel failed.");
      setStatus("Arrived at " + data.location.name + ".");
      window.location.reload();
    } catch (error) {
      button.disabled = false;
      button.textContent = "Try again";
      appendConversation("assistant", error.message);
    }
  }
  async function requestNpcAdvice(message, opening = false) {
    if (!selectedCharacter) return;
    if (!opening) appendConversation("user", message);
    const sendButton = form.querySelector("button");
    sendButton.disabled = true;
    try {
      const response = await fetch(config.npcInteractUrl, {
        method: "POST", headers: {"Content-Type":"application/json"},
        body: JSON.stringify({encounter_id:selectedCharacter.id, message, is_opening:opening})
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "NPC conversation failed.");
      appendConversation("assistant", data.reply || data.response || "The character has nothing to add right now.");
      conversationStarted = true;
    } catch (error) { appendConversation("assistant", error.message); }
    finally { sendButton.disabled = false; }
  }
  form.addEventListener("submit", event => {
    event.preventDefault();
    const message = input.value.trim();
    if (!message) return;
    input.value = "";
    requestNpcAdvice(message);
  });
  document.getElementById("interactionClose").addEventListener("click", () => { panel.hidden = true; selectedCharacter = null; });
  function normalizeEnvironment(type, safeHub = false) {
    const allowed = ["grassland", "desert", "ocean", "city", "village", "swamp", "forest", "boss_arena"];
    return allowed.includes(type) ? type : (safeHub ? "village" : "grassland");
  }
  function buildGame(world, encounters) {
    if (!window.Phaser) {
      loadingEl.textContent = "The game engine could not load. Check your internet connection and refresh.";
      return;
    }
    const configGame = {
      type: Phaser.AUTO, parent: "rpg-world-game", width: 1280, height: 720,
      pixelArt: true, backgroundColor: "#83b9d2",
      scale: { mode: Phaser.Scale.RESIZE, autoCenter: Phaser.Scale.CENTER_BOTH },
      physics: { default: "arcade", arcade: { gravity: { y: 1100 }, debug: false } },
      scene: { preload, create, update }
    };
    new Phaser.Game(configGame);

    function preload() {
      this.load.image("hub-bg", config.assets.backgrounds.hub);
      Object.entries(config.assets.backgrounds).forEach(([type, path]) => {
        if (type !== "hub") this.load.image("background-" + type, path);
      });
      this.load.image("player-original", config.assets.player);
      this.load.image("npc-friendly-original", config.assets.npcs.friendly);
      this.load.image("npc-neutral-original", config.assets.npcs.neutral);
      this.load.image("npc-hostile-original", config.assets.npcs.hostile);
      this.load.image("shop-original", config.assets.shop);
      this.load.image("enemy-regular-original", config.assets.enemies.regular);
      this.load.image("enemy-miniboss-original", config.assets.enemies.miniboss);
      this.load.image("enemy-boss-original", config.assets.enemies.boss);
      this.load.image("portal-original", config.assets.portal);
    }
    function create() {
      const scene = this;
      gameScene = scene;
      const currentLocation = world?.current_location || {
        name: "The Crossroads", location_type: "village", is_safe_hub: true
      };
      const environment = normalizeEnvironment(currentLocation.location_type, currentLocation.is_safe_hub);
      const destinations = (world?.locations || []).filter(location => location.status === "unlocked" && !location.is_current);
      const isHub = !!currentLocation.is_safe_hub;
      const worldWidth = isHub ? Math.max(2100, 1850 + destinations.length * 120) : 4400;
      const worldHeight = 720, groundY = 610;
      scene.physics.world.setBounds(0, 0, worldWidth, worldHeight);
      // Adventure backgrounds repeat horizontally at their natural aspect ratio.
      // The Crossroads remains a single hub scene; generated ground is unchanged.
      const backgroundKey = isHub ? "hub-bg" : "background-" + environment;
      if (isHub) {
        scene.add.image(0, 0, backgroundKey)
          .setOrigin(0, 0)
          .setDisplaySize(worldWidth, worldHeight)
          .setScrollFactor(1)
          .setDepth(0);
      } else {
        const backgroundSource = scene.textures.get(backgroundKey).getSourceImage();
        const tileScale = worldHeight / backgroundSource.height;
        scene.add.tileSprite(0, 0, worldWidth, worldHeight, backgroundKey)
          .setOrigin(0, 0)
          .setTileScale(tileScale, tileScale)
          .setScrollFactor(1)
          .setDepth(0);
      }

      makeTransparentTexture(scene, "player-clean", "player-original");
      makeTransparentTexture(scene, "npc-friendly-clean", "npc-friendly-original");
      makeTransparentTexture(scene, "npc-neutral-clean", "npc-neutral-original");
      makeTransparentTexture(scene, "npc-hostile-clean", "npc-hostile-original");
      makeTransparentTexture(scene, "shop-clean", "shop-original");
      makeTransparentTexture(scene, "enemy-regular-clean", "enemy-regular-original");
      makeTransparentTexture(scene, "enemy-miniboss-clean", "enemy-miniboss-original");
      makeTransparentTexture(scene, "enemy-boss-clean", "enemy-boss-original");
      makeTransparentTexture(scene, "portal-clean", "portal-original");

      // Each environment gets a matching walkable surface and ground detail.
      const floorPalette = {
        grassland:[0x4a3928,0x568d43,0x9ab85a,0x654434,0x51382d],
        forest:[0x2d392d,0x315c3c,0x5e8050,0x493a2d,0x304a35],
        swamp:[0x39483a,0x53634a,0x7a855b,0x4b4b35,0x394333],
        desert:[0x9b673d,0xc99a5d,0xe4c17e,0xb17a48,0x98663e],
        ocean:[0x9c794b,0xe1c58b,0xf3dfa9,0xb79561,0x9b794e],
        city:[0x393d49,0x777b83,0xa7a9a9,0x555963,0x414550],
        village:[0x3d2b25,0x568d43,0x9ab85a,0x654434,0x51382d],
        boss_arena:[0x292735,0x625d6c,0x928b9b,0x464250,0x33303c]
      };
      const floor = floorPalette[environment] || floorPalette.grassland;
      scene.add.rectangle(worldWidth/2, groundY+46, worldWidth, 100, floor[0]).setDepth(2);
      scene.add.rectangle(worldWidth/2, groundY, worldWidth, 22, floor[1]).setDepth(3);
      scene.add.rectangle(worldWidth/2, groundY+13, worldWidth, 5, floor[2]).setDepth(3);
      for (let x=0; x<worldWidth; x+=54) {
        scene.add.rectangle(x+25, groundY+48, 48, 7, x%108===0 ? floor[3] : floor[4]).setDepth(3);
      }
      scene.characters = [];
      if (currentLocation.is_safe_hub) {
        const shop = scene.add.image(280, groundY-5, "shop-clean").setDisplaySize(230, 230).setDepth(4);
        shop.setInteractive({ useHandCursor: true });
        const shopCharacter = {id:"village-shop", name:"Village Shop", type:"shop", description:"Browse the equipment you already own and manage your loadout.", x:280, sprite:shop};
        scene.characters.push(shopCharacter);
        shop.on("pointerdown", () => showCharacter(shopCharacter));
        scene.add.text(280, groundY-140, "SHOP", {fontFamily:"Arial",fontSize:"18px",fontStyle:"bold",color:"#ffffff",stroke:"#172033",strokeThickness:4}).setOrigin(.5).setDepth(6);
      }

      const hasSavedSpawn = config.spawnX !== null &&
        config.spawnX !== undefined && config.spawnX !== "";
      const requestedSpawnX = hasSavedSpawn ? Number(config.spawnX) : NaN;
      const defaultSpawnX = isHub ? 950 : 230;
      const spawnX = Number.isFinite(requestedSpawnX)
        ? Phaser.Math.Clamp(requestedSpawnX, 100, worldWidth - 100)
        : defaultSpawnX;
      const player = scene.physics.add.sprite(spawnX, groundY-65, "player-clean");
      player.setDisplaySize(92, 112).setDepth(8).setCollideWorldBounds(true);
      player.body.setSize(45, 90).setOffset(player.width/2-22, player.height-90);
      player.setBounce(0);
      scene.player = player;
      scene.ground = scene.add.rectangle(worldWidth/2, groundY+12, worldWidth, 24, 0x000000, 0).setVisible(false);
      scene.physics.add.existing(scene.ground, true);
      scene.physics.add.collider(player, scene.ground);
      scene.cursors = scene.input.keyboard.createCursorKeys();
      scene.keys = scene.input.keyboard.addKeys("A,D,E,SPACE");
      scene.nearby = null;
      scene.characters = scene.characters || [];
      scene.randomEncounterCandidates = [];
      scene.randomEncounterCooldown = 0;
      scene.randomEncounterDistance = 0;
      scene.randomEncounterBusy = false;

      destinations.forEach((destination, index) => {
        const x = destination.is_safe_hub ? 350 :
          (currentLocation.is_safe_hub ? 1480 + index * 140 : 1630 + index * 110);
        const y = groundY - 48;
        const glow = scene.add.circle(x, y, 52, 0x38f06b, 0.18).setDepth(5);
        const portalSprite = scene.add.image(x, groundY - 62, "portal-clean")
          .setDisplaySize(94, 124).setDepth(7);
        const label = scene.add.text(x, groundY - 137, destination.name, {
          fontFamily:"Arial",fontSize:"14px",fontStyle:"bold",color:"#ffffff",
          stroke:"#172033",strokeThickness:4,align:"center"
        }).setOrigin(.5).setDepth(9);
        const portal = {id:"portal-" + destination.id, name:"Portal", type:"portal",
          description:"A passage to another unlocked campaign location.", destination, x,
          sprite:portalSprite, label, decorations:[glow]};
        scene.characters.push(portal);
        portalSprite.setInteractive({useHandCursor:true});
        portalSprite.on("pointerdown", () => showCharacter(portal));
      });

      const entries = encounters || [];
      const npcEntries = entries.filter(e => e.type === "npc");
      // Keep the grass patches as permanent area features, even after
      // every regular enemy has been defeated. Only available enemies remain
      // eligible for a new random encounter.
      const regularMobEntries = entries.filter(e =>
        e.is_combatant && e.type !== "npc" && e.type !== "miniboss" && e.type !== "boss"
      );
      const regularMobs = regularMobEntries.filter(e =>
        e.status === "available" || (e.status === "defeated" && e.is_repeatable)
      );
      const specialMobs = entries.filter(e => e.is_combatant &&
        (e.type === "miniboss" || e.type === "boss")
      ).sort((a, b) => {
        const order = {miniboss: 0, boss: 1};
        return (order[a.type] ?? 2) - (order[b.type] ?? 2);
      });

      // NPCs are spaced along the route. Boss encounters are held for the
      // far end so the player discovers them after exploring the area.
      const npcStart = 650;
      const npcEnd = Math.max(npcStart + 300, worldWidth - (isHub ? 500 : 1250));
      npcEntries.forEach((entry, index) => {
        const x = npcStart + ((index + 1) / (npcEntries.length + 1)) * (npcEnd - npcStart);
        addVisibleEncounterCharacter(scene, entry, x, groundY);
      });

      // Normal mobs are not rendered as clickable characters. They are selected
      // from this pool when the player walks through the grass encounter zone.
      scene.randomEncounterCandidates = regularMobs;

      const specialStart = Math.max(1200, worldWidth - 1050);
      specialMobs.forEach((entry, index) => {
        // Explicit ordering guarantees the mini-boss stands before the final boss.
        const x = specialStart + index * 360;
        addVisibleEncounterCharacter(scene, entry, Math.min(x, worldWidth - 430), groundY);
      });

      // Clearly marked grass patches indicate where random encounters can occur.
      if (!isHub && regularMobEntries.length) {
        scene.grassEncounterZones = [];
        const zoneStart = 430, zoneEnd = worldWidth - 850;
        const zoneCount = 4;
        for (let i = 0; i < zoneCount; i++) {
          const zoneX = zoneStart + (i + 0.5) * ((zoneEnd - zoneStart) / zoneCount);
          const zoneWidth = Math.min(390, (zoneEnd - zoneStart) / zoneCount - 35);
          scene.grassEncounterZones.push({left: zoneX - zoneWidth / 2, right: zoneX + zoneWidth / 2});
          for (let tuft = 0; tuft < 18; tuft++) {
            const tx = zoneX - zoneWidth / 2 + (tuft / 17) * zoneWidth;
            const height = 9 + (tuft % 3) * 4;
            scene.add.triangle(tx, groundY - 10, -5, 0, 5, 0, 0, -height, 0x4f9b45, 0.9).setDepth(4);
          }
        }
      } else {
        scene.grassEncounterZones = [];
      }
      scene.cameras.main.setBounds(0,0,worldWidth,worldHeight);
      scene.cameras.main.startFollow(player, true, .08, .08);
      scene.cameras.main.setDeadzone(300, 180);
      scene.input.keyboard.on("keydown-E", () => {
        if (scene.nearby) showCharacter(scene.nearby);
        else setStatus("Walk closer to a character or the shop to interact.");
      });
      scene.input.keyboard.on("keydown-SPACE", () => {
        if (player.body.blocked.down || player.body.touching.down) player.setVelocityY(-480);
      });
      locationChip.textContent = "CHAPTER " + (world?.current_chapter || 1) + " · " + (currentLocation.name || "The Crossroads") + " · " + environment.replace("_", " ").toUpperCase();
      loadingEl.hidden = true;
      setStatus("Explore " + (currentLocation.name || "The Crossroads") + ". Find a portal to travel between discovered locations.");
    }
    function update() {
      if (!this.player) return;
      const left = this.cursors.left.isDown || this.keys.A.isDown;
      const right = this.cursors.right.isDown || this.keys.D.isDown;
      this.player.setVelocityX(left ? -230 : right ? 230 : 0);
      if (left) this.player.setFlipX(true);
      if (right) this.player.setFlipX(false);
      this.nearby = null;

      // Pokémon-style encounter checks only happen while walking on the ground
      // inside one of the marked grass patches. A cooldown prevents rapid repeats.
      if (this.randomEncounterCooldown > 0) this.randomEncounterCooldown -= this.game.loop.delta;
      const movingOnGround = (left || right) &&
        (this.player.body.blocked.down || this.player.body.touching.down);
      const inGrass = (this.grassEncounterZones || []).some(zone =>
        this.player.x >= zone.left && this.player.x <= zone.right
      );
      if (movingOnGround && inGrass && !this.randomEncounterBusy &&
          this.randomEncounterCooldown <= 0 && this.randomEncounterCandidates.length) {
        if (Phaser.Math.Between(1, 100) <= 9) {
          this.randomEncounterBusy = true;
          const encounter = Phaser.Utils.Array.GetRandom(this.randomEncounterCandidates);
          setStatus("A wild " + encounter.name + " appeared!");
          startEncounterBattle(encounter);
          return;
        }
        this.randomEncounterCooldown = 850;
      }
      let nearest = null, nearestDistance = 9999;
      for (const character of this.characters) {
        const distance = Math.abs(character.x - this.player.x);
        if (distance < nearestDistance) { nearestDistance = distance; nearest = character; }
      }
      if (nearest && nearestDistance < 125) {
        this.nearby = nearest;
        setStatus("Press E to interact with " + nearest.name + ".");
      } else setStatus("Explore this area. Walk close to a character or portal and press E.");
    }
  }
  async function initialize() {
    try {
      if (!config.campaignId) {
        locationChip.textContent = "The Crossroads";
        buildGame(null, []);
        return;
      }
      const worldResponse = await fetch(config.worldUrl + "?campaign_id=" + config.campaignId);
      if (!worldResponse.ok) throw new Error("Your campaign world could not be loaded.");
      worldData = await worldResponse.json();
      const location = worldData.current_location;
      if (!location) throw new Error("Your campaign does not have a current location yet.");
      currentLocationId = location.id;
      locationChip.textContent = "CHAPTER " + worldData.current_chapter + " · " + location.name;
      if (location.is_safe_hub) {
        buildGame(worldData, []);
        return;
      }
      let encounterResponse = await fetch(config.encountersUrl + "?campaign_id=" + worldData.campaign_id + "&location_id=" + currentLocationId);
      let encounterData = encounterResponse.ok ? await encounterResponse.json() : null;
      if (encounterResponse.ok && !encounterData.generated) {
        setStatus("The Game Master is preparing this area's inhabitants...");
        const generatedResponse = await fetch(config.generateEncountersUrl, {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({campaign_id: worldData.campaign_id, location_id: currentLocationId})
        });
        const generatedData = await generatedResponse.json();
        if (!generatedResponse.ok) throw new Error(generatedData.error || "Could not generate this area's encounters.");
        encounterResponse = await fetch(config.encountersUrl + "?campaign_id=" + worldData.campaign_id + "&location_id=" + currentLocationId);
        encounterData = encounterResponse.ok ? await encounterResponse.json() : null;
      }
      buildGame(worldData, encounterData?.encounters || []);
    } catch (error) {
      loadingEl.textContent = error.message;
      setStatus(error.message);
    }
  }
  initialize();
})();