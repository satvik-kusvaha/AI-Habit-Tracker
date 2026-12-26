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
      fight.addEventListener("click", () => {
        const battleForm = document.createElement("form");
        battleForm.method = "POST";
        battleForm.action = config.battleUrl;
        const field = document.createElement("input");
        field.type = "hidden"; field.name = "encounter_id"; field.value = character.id;
        battleForm.appendChild(field); document.body.appendChild(battleForm); battleForm.submit();
      });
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
      this.load.image("hub-bg", config.assets.background);
      this.load.image("player-original", config.assets.player);
      this.load.image("npc-original", config.assets.npc);
      this.load.image("shop-original", config.assets.shop);
    }
    function create() {
      const scene = this;
      gameScene = scene;
      const destinationCount = (world?.locations || []).filter(location =>
        location.status === "unlocked" && !location.is_current
      ).length;
      const worldWidth = Math.max(1900, 1580 + destinationCount * 170), worldHeight = 720, groundY = 610;
      scene.physics.world.setBounds(0, 0, worldWidth, worldHeight);
      const bg = scene.add.image(0, 0, "hub-bg").setOrigin(0,0);
      bg.setDisplaySize(worldWidth, worldHeight).setScrollFactor(0);
      makeTransparentTexture(scene, "player-clean", "player-original");
      makeTransparentTexture(scene, "npc-clean", "npc-original");
      makeTransparentTexture(scene, "shop-clean", "shop-original");

      // A simple layered platform gives the first hub a consistent walkable floor.
      scene.add.rectangle(worldWidth/2, groundY+46, worldWidth, 100, 0x3d2b25).setDepth(2);
      scene.add.rectangle(worldWidth/2, groundY, worldWidth, 22, 0x568d43).setDepth(3);
      scene.add.rectangle(worldWidth/2, groundY+13, worldWidth, 5, 0x9ab85a).setDepth(3);
      for (let x=0; x<worldWidth; x+=54) {
        scene.add.rectangle(x+25, groundY+48, 48, 7, x%108===0 ? 0x654434 : 0x51382d).setDepth(3);
      }
      const shop = scene.add.image(280, groundY-5, "shop-clean").setDisplaySize(230, 230).setDepth(4);
      shop.setInteractive({ useHandCursor: true });
      const shopCharacter = {id:"village-shop", name:"Village Shop", type:"shop", description:"Browse the equipment you already own and manage your loadout.", x:280, sprite:shop};
      scene.characters = [shopCharacter];
      shop.on("pointerdown", () => showCharacter(shopCharacter));
      scene.add.text(280, groundY-140, "SHOP", {fontFamily:"Arial",fontSize:"18px",fontStyle:"bold",color:"#ffffff",stroke:"#172033",strokeThickness:4}).setOrigin(.5).setDepth(6);

      const player = scene.physics.add.sprite(640, groundY-65, "player-clean");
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

      const destinations = (world?.locations || []).filter(location =>
        location.status === "unlocked" && !location.is_current
      );
      destinations.forEach((destination, index) => {
        const x = 1580 + index * 170;
        const y = groundY - 48;
        const glow = scene.add.circle(x, y, 37, 0x38f06b, 0.22).setDepth(5);
        const outer = scene.add.circle(x, y, 29, 0x35e65d, 0.95).setDepth(6);
        const inner = scene.add.circle(x, y, 20, 0x0b6b3d, 1).setDepth(7);
        const core = scene.add.circle(x, y, 11, 0x7cff91, 0.9).setDepth(8);
        const label = scene.add.text(x, groundY - 103, destination.name, {
          fontFamily:"Arial",fontSize:"14px",fontStyle:"bold",color:"#ffffff",
          stroke:"#172033",strokeThickness:4,align:"center"
        }).setOrigin(.5).setDepth(9);
        const portal = {id:"portal-" + destination.id, name:"Portal", type:"portal",
          description:"A passage to another unlocked campaign location.", destination, x,
          sprite:outer, label, decorations:[glow,inner,core]};
        scene.characters.push(portal);
        outer.setInteractive({useHandCursor:true});
        outer.on("pointerdown", () => showCharacter(portal));
      });

      const entries = encounters || [];
      const npcEntries = entries.filter(e => e.type === "npc");
      const combatEntries = entries.filter(e => e.is_combatant);
      const placements = [850, 1080, 1330, 1570, 1760];
      [...npcEntries, ...combatEntries].forEach((entry,index) => {
        const x = placements[index % placements.length];
        const sprite = scene.add.image(x, groundY-50, "npc-clean").setDisplaySize(76, 94).setDepth(7);
        const tint = entry.status === "locked" ? 0x777777 :
          entry.type === "npc" ? 0x9dffb0 :
          entry.type === "boss" ? 0xd5a2ff :
          entry.type === "miniboss" ? 0xffbd70 : 0xff9999;
        sprite.setTint(tint);
        if (entry.status === "defeated") sprite.setAlpha(entry.is_repeatable ? 0.85 : 0.5);
        const typeLabel = entry.status === "locked" ? "LOCKED" :
          entry.status === "defeated" ? (entry.is_repeatable ? "DEFEATED · REPEATABLE" : "DEFEATED") :
          entry.type.toUpperCase();
        const label = scene.add.text(x, groundY-124, entry.name + "\\n" + typeLabel, {
          fontFamily:"Arial",fontSize:"13px",fontStyle:"bold",color:"#ffffff",
          stroke:"#172033",strokeThickness:4,align:"center"
        }).setOrigin(.5).setDepth(9);
        const character = {...entry, x, sprite, label};
        scene.characters.push(character);
        sprite.setInteractive({useHandCursor:true});
        sprite.on("pointerdown", () => showCharacter(character));
      });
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
      scene.add.text(28, 30, "THE CROSSROADS", {fontFamily:"Arial",fontSize:"20px",fontStyle:"bold",color:"#ffffff",stroke:"#172033",strokeThickness:5}).setScrollFactor(0).setDepth(20);
      loadingEl.hidden = true;
      setStatus("Use A/D or the arrow keys to move. Press E near a character to interact.");
    }
    function update() {
      if (!this.player) return;
      const left = this.cursors.left.isDown || this.keys.A.isDown;
      const right = this.cursors.right.isDown || this.keys.D.isDown;
      this.player.setVelocityX(left ? -230 : right ? 230 : 0);
      if (left) this.player.setFlipX(true);
      if (right) this.player.setFlipX(false);
      this.nearby = null;
      let nearest = null, nearestDistance = 9999;
      for (const character of this.characters) {
        const distance = Math.abs(character.x - this.player.x);
        if (distance < nearestDistance) { nearestDistance = distance; nearest = character; }
      }
      if (nearest && nearestDistance < 125) {
        this.nearby = nearest;
        setStatus("Press E to interact with " + nearest.name + ".");
      } else setStatus("Explore the hub. Walk close to a character and press E.");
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
      locationChip.textContent = location.name;
      const encounterResponse = await fetch(config.encountersUrl + "?campaign_id=" + worldData.campaign_id + "&location_id=" + currentLocationId);
      let encounters = [];
      if (encounterResponse.ok) {
        const encounterData = await encounterResponse.json();
        encounters = encounterData.encounters || [];
      }
      buildGame(worldData, encounters);
    } catch (error) {
      loadingEl.textContent = error.message;
      setStatus(error.message);
    }
  }
  initialize();
})();