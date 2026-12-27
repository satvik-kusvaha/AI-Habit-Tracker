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
  function normalizeEnvironment(type, safeHub = false) {
    const allowed = ["grassland", "desert", "ocean", "city", "village", "swamp", "forest", "boss_arena"];
    return allowed.includes(type) ? type : (safeHub ? "village" : "grassland");
  }
  function drawEnvironmentBackground(type, width, height) {
    const canvas = document.createElement("canvas");
    canvas.width = width; canvas.height = height;
    const ctx = canvas.getContext("2d");
    const palettes = {
      grassland:["#83c7ee","#d8efff","#75b85e","#4b873f","#8ab65a"],
      forest:["#426b58","#b2c7a2","#28533c","#183d2e","#315c3c"],
      swamp:["#536d5a","#b2b98a","#536e48","#354d39","#53634a"],
      desert:["#f2bd79","#ffe5b7","#dca45f","#b97843","#c48a4c"],
      ocean:["#65b9df","#d6f2ff","#258bb0","#176783","#e4c27d"],
      city:["#8299b5","#d6dce8","#59677d","#39465b","#626b78"],
      village:["#8dc9e9","#e4f3ff","#6a9e58","#477b43","#5b9148"],
      boss_arena:["#4d526f","#9290a9","#514d61","#302d3b","#62586b"]
    };
    const p = palettes[type] || palettes.grassland;
    const sky = ctx.createLinearGradient(0,0,0,610);
    sky.addColorStop(0,p[0]); sky.addColorStop(1,p[1]);
    ctx.fillStyle=sky; ctx.fillRect(0,0,width,height);
    ctx.fillStyle=type==="boss_arena" ? "#e7d6c0" : "#fff0b5";
    ctx.fillRect(1510,85,72,72);
    if(type==="ocean"){
      ctx.fillStyle="#d7f4ff";ctx.fillRect(0,350,width,12);
      ctx.fillStyle=p[2];ctx.fillRect(0,362,width,248);
      for(let x=0;x<width;x+=110){ctx.fillStyle="#8bd3e5";ctx.fillRect(x,390+(x%3)*13,70,5);ctx.fillStyle="#d8f1e9";ctx.fillRect(x+28,455+(x%4)*9,45,4);}
    } else {
      ctx.fillStyle=p[2];ctx.beginPath();ctx.moveTo(0,500);
      for(let x=0;x<=width;x+=100)ctx.lineTo(x,455+Math.sin(x/180)*38);
      ctx.lineTo(width,610);ctx.lineTo(0,610);ctx.closePath();ctx.fill();
      ctx.fillStyle=p[3];ctx.beginPath();ctx.moveTo(0,555);
      for(let x=0;x<=width;x+=90)ctx.lineTo(x,520+Math.sin(x/145+1)*25);
      ctx.lineTo(width,610);ctx.lineTo(0,610);ctx.closePath();ctx.fill();
      if(type==="city"){
        for(let x=30;x<width;x+=145){const h=100+(x*17%190),w=90+(x*7%35);ctx.fillStyle=x%2?"#53627b":"#68758b";ctx.fillRect(x,550-h,w,h);ctx.fillStyle="#f4d89a";for(let wy=565-h;wy<535;wy+=28)for(let wx=x+14;wx<x+w-8;wx+=25)ctx.fillRect(wx,wy,9,12);}
      } else if(type==="village"){
        for(let x=100;x<width;x+=360){ctx.fillStyle="#f1d6a4";ctx.fillRect(x,405,170,150);ctx.fillStyle="#914f43";ctx.beginPath();ctx.moveTo(x-18,410);ctx.lineTo(x+85,320);ctx.lineTo(x+188,410);ctx.closePath();ctx.fill();ctx.fillStyle="#76503b";ctx.fillRect(x+68,470,38,85);ctx.fillStyle="#9fc7d5";ctx.fillRect(x+22,440,35,32);ctx.fillRect(x+118,440,30,32);}
      } else if(type==="forest"){
        for(let x=20;x<width;x+=105){
          const trunk=65+(x*11%40), top=220+(x*7%95);
          ctx.fillStyle="#493a2d";ctx.fillRect(x+30,top+90,28,280);
          ctx.fillStyle=x%2?"#1f5037":"#2e6745";
          ctx.beginPath();ctx.moveTo(x-15,top+135);ctx.lineTo(x+44,top);ctx.lineTo(x+105,top+135);ctx.closePath();ctx.fill();
          ctx.fillStyle="#3b7a4e";ctx.beginPath();ctx.moveTo(x-8,top+90);ctx.lineTo(x+44,top-25);ctx.lineTo(x+98,top+90);ctx.closePath();ctx.fill();
        }
      } else if(type==="swamp"){
        ctx.fillStyle="#526c50";ctx.fillRect(0,510,width,100);
        for(let x=40;x<width;x+=210){
          ctx.fillStyle="#304c3b";ctx.fillRect(x+35,430,22,145);
          ctx.fillStyle="#496d4c";ctx.fillRect(x,405,90,22);
          ctx.fillStyle="#7c8b5b";ctx.fillRect(x-12,520,125,22);
          ctx.fillStyle="#9aab72";ctx.fillRect(x+130,575,55,8);
        }
        for(let x=120;x<width;x+=360){ctx.fillStyle="#78906b";ctx.fillRect(x,565,160,20);ctx.fillStyle="#b0bd82";ctx.fillRect(x+35,570,45,5);}
      } else if(type==="desert"){
        ctx.fillStyle="#a66c38";ctx.fillRect(250,390,22,170);ctx.fillRect(220,425,82,18);ctx.fillStyle="#b87940";ctx.beginPath();ctx.moveTo(950,550);ctx.lineTo(1100,360);ctx.lineTo(1250,550);ctx.closePath();ctx.fill();
      } else if(type==="boss_arena"){
        for(let x=120;x<width;x+=390){ctx.fillStyle="#777184";ctx.fillRect(x,270,62,300);ctx.fillStyle="#aaa3ad";ctx.fillRect(x-12,255,86,24);}ctx.fillStyle="#292735";ctx.fillRect(0,570,width,40);
      } else {
        for(let x=80;x<width;x+=170){ctx.fillStyle="#2d673b";ctx.fillRect(x,485,22,85);ctx.fillRect(x-20,460,62,22);}
      }
    }
    ctx.fillStyle=p[4];ctx.fillRect(0,610,width,110);
    ctx.fillStyle=type==="ocean"?"#f0d59a":(type==="boss_arena"||type==="city"?"#55505b":p[3]);
    ctx.fillRect(0,610,width,18);
    for(let x=0;x<width;x+=56){ctx.fillStyle=type==="ocean"?"#c6a66e":(type==="boss_arena"||type==="city"?"#77717a":p[2]);ctx.fillRect(x+8,650+(x%3)*8,34,5);}
    return canvas;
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
      this.load.image("hub-bg", config.assets.background);
      this.load.image("player-original", config.assets.player);
      this.load.image("npc-original", config.assets.npc);
      this.load.image("shop-original", config.assets.shop);
    }
    function create() {
      const scene = this;
      gameScene = scene;
      const currentLocation = world?.current_location || {
        name: "The Crossroads", location_type: "village", is_safe_hub: true
      };
      const environment = normalizeEnvironment(currentLocation.location_type, currentLocation.is_safe_hub);
      const destinations = (world?.locations || []).filter(location => location.status === "unlocked" && !location.is_current);
      const worldWidth = Math.max(1900, 1750 + destinations.length * 110), worldHeight = 720, groundY = 610;
      scene.physics.world.setBounds(0, 0, worldWidth, worldHeight);
      const backgroundCanvas = currentLocation.is_safe_hub ? null : drawEnvironmentBackground(environment, worldWidth, worldHeight);
      if (backgroundCanvas) {
        scene.textures.addCanvas("active-location-bg", backgroundCanvas);
        scene.add.image(0, 0, "active-location-bg").setOrigin(0,0).setDepth(0);
      } else {
        const bg = scene.add.image(0, 0, "hub-bg").setOrigin(0,0);
        bg.setDisplaySize(worldWidth, worldHeight).setScrollFactor(1).setDepth(0);
      }
      makeTransparentTexture(scene, "player-clean", "player-original");
      makeTransparentTexture(scene, "npc-clean", "npc-original");
      makeTransparentTexture(scene, "shop-clean", "shop-original");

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

      const player = scene.physics.add.sprite(950, groundY-65, "player-clean");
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

      destinations.forEach((destination, index) => {
        const x = destination.is_safe_hub ? 350 :
          (currentLocation.is_safe_hub ? 1480 + index * 140 : 1630 + index * 110);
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
      const placements = [570, 760, 1040, 1260, 1450, 1530];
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