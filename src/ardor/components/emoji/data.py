"""The emoji `EmojiPicker` offers: a compact set of common ones, with their Unicode (CLDR short) names for the search.

Written by hand for this library, from the Unicode emoji names; nothing is downloaded or copied from another list.
It is longer than a code file usually is (about 400 entries) because it is data: one `emoji name` per line.
Only single code point emoji, so a value always compares equal and renders the same everywhere.
"""

from __future__ import annotations

# (key, Lucide icon of the tab, title, one `emoji name` per line)
_RAW = (
    (
        "smileys",
        "smile",
        "Smileys",
        """
😀 grinning face
😃 grinning face with big eyes
😄 grinning face with smiling eyes
😁 beaming face with smiling eyes
😆 grinning squinting face
😅 grinning face with sweat
🤣 rolling on the floor laughing
😂 face with tears of joy
🙂 slightly smiling face
🙃 upside-down face
😉 winking face
😊 smiling face with smiling eyes
😇 smiling face with halo
🥰 smiling face with hearts
😍 smiling face with heart-eyes
🤩 star-struck
😘 face blowing a kiss
😋 face savoring food
😛 face with tongue
😜 winking face with tongue
🤪 zany face
🤗 smiling face with open hands
🤔 thinking face
🤐 zipper-mouth face
🤨 face with raised eyebrow
😐 neutral face
😑 expressionless face
😶 face without mouth
😏 smirking face
😒 unamused face
🙄 face with rolling eyes
😬 grimacing face
😌 relieved face
😔 pensive face
😪 sleepy face
😴 sleeping face
😷 face with medical mask
🤒 face with thermometer
🤕 face with head-bandage
🤢 nauseated face
🤮 face vomiting
🥵 hot face
🥶 cold face
🥴 woozy face
😵 face with crossed-out eyes
🤯 exploding head
🤠 cowboy hat face
🥳 partying face
😎 smiling face with sunglasses
🤓 nerd face
🧐 face with monocle
😕 confused face
😟 worried face
🙁 slightly frowning face
😮 face with open mouth
😲 astonished face
😳 flushed face
🥺 pleading face
😢 crying face
😭 loudly crying face
😱 face screaming in fear
😖 confounded face
😞 disappointed face
😓 downcast face with sweat
😩 weary face
😫 tired face
🥱 yawning face
😤 face with steam from nose
😡 enraged face
😠 angry face
🤬 face with symbols on mouth
😈 smiling face with horns
💀 skull
💩 pile of poo
🤡 clown face
👻 ghost
👽 alien
🤖 robot
😺 grinning cat
😻 smiling cat with heart-eyes
🙈 see-no-evil monkey
""",
    ),
    (
        "people",
        "hand",
        "People",
        """
👋 waving hand
🤚 raised back of hand
✋ raised hand
👌 OK hand
🤌 pinched fingers
🤞 crossed fingers
🤟 love-you gesture
🤘 sign of the horns
🤙 call me hand
👈 backhand index pointing left
👉 backhand index pointing right
👆 backhand index pointing up
👇 backhand index pointing down
👍 thumbs up
👎 thumbs down
✊ raised fist
👊 oncoming fist
🤛 left-facing fist
🤜 right-facing fist
👏 clapping hands
🙌 raising hands
👐 open hands
🤝 handshake
🙏 folded hands
💪 flexed biceps
👀 eyes
👂 ear
👃 nose
🧠 brain
👶 baby
🧑 person
👨 man
👩 woman
🧓 older person
👴 old man
👵 old woman
👮 police officer
🧙 mage
🧚 fairy
🧛 vampire
🧜 merperson
🧞 genie
🧟 zombie
💃 woman dancing
🕺 man dancing
🏃 person running
🚶 person walking
🧗 person climbing
🏄 person surfing
🚴 person biking
🛀 person taking bath
💅 nail polish
💋 kiss mark
""",
    ),
    (
        "nature",
        "leaf",
        "Nature",
        """
🐶 dog face
🐱 cat face
🐭 mouse face
🐹 hamster
🐰 rabbit face
🦊 fox
🐻 bear
🐼 panda
🐨 koala
🐯 tiger face
🦁 lion
🐮 cow face
🐷 pig face
🐸 frog
🐵 monkey face
🐔 chicken
🐧 penguin
🐦 bird
🐤 baby chick
🦆 duck
🦅 eagle
🦉 owl
🦇 bat
🐺 wolf
🐗 boar
🐴 horse face
🦄 unicorn
🐝 honeybee
🐛 bug
🦋 butterfly
🐌 snail
🐞 lady beetle
🐜 ant
🦂 scorpion
🐢 turtle
🐍 snake
🦎 lizard
🐙 octopus
🦑 squid
🦀 crab
🐠 tropical fish
🐟 fish
🐬 dolphin
🐳 spouting whale
🐋 whale
🦈 shark
🐊 crocodile
🐘 elephant
🦒 giraffe
🌵 cactus
🌲 evergreen tree
🌳 deciduous tree
🌴 palm tree
🌱 seedling
🌿 herb
🍀 four leaf clover
🍁 maple leaf
🍂 fallen leaf
🍄 mushroom
🌸 cherry blossom
🌹 rose
🌻 sunflower
🌼 blossom
🌷 tulip
🌍 globe showing Europe-Africa
🌙 crescent moon
⭐ star
🌟 glowing star
✨ sparkles
⚡ high voltage
🔥 fire
🌈 rainbow
⛅ sun behind cloud
💧 droplet
🌊 water wave
""",
    ),
    (
        "food",
        "utensils",
        "Food",
        """
🍏 green apple
🍎 red apple
🍐 pear
🍊 tangerine
🍋 lemon
🍌 banana
🍉 watermelon
🍇 grapes
🍓 strawberry
🫐 blueberries
🍒 cherries
🍑 peach
🥭 mango
🍍 pineapple
🥥 coconut
🥝 kiwi fruit
🍅 tomato
🥑 avocado
🥦 broccoli
🥕 carrot
🌽 ear of corn
🥔 potato
🍞 bread
🥐 croissant
🧀 cheese wedge
🥚 egg
🥓 bacon
🍔 hamburger
🍟 french fries
🍕 pizza
🌭 hot dog
🌮 taco
🥗 green salad
🍝 spaghetti
🍜 steaming bowl
🍣 sushi
🍦 soft ice cream
🍩 doughnut
🍪 cookie
🎂 birthday cake
🍫 chocolate bar
🍿 popcorn
☕ hot beverage
🍵 teacup without handle
🍺 beer mug
🍷 wine glass
🥂 clinking glasses
""",
    ),
    (
        "activities",
        "trophy",
        "Activities and travel",
        """
⚽ soccer ball
🏀 basketball
🏈 american football
⚾ baseball
🎾 tennis
🏐 volleyball
🏉 rugby football
🎱 pool 8 ball
🏓 ping pong
🥊 boxing glove
🎯 bullseye
🎮 video game
🎲 game die
🧩 puzzle piece
🎨 artist palette
🎭 performing arts
🎤 microphone
🎧 headphone
🎸 guitar
🎹 musical keyboard
🥁 drum
🎬 clapper board
🏆 trophy
🥇 1st place medal
🚗 automobile
🚕 taxi
🚌 bus
🚓 police car
🚑 ambulance
🚒 fire engine
🚲 bicycle
🛴 kick scooter
🚀 rocket
🛸 flying saucer
🚁 helicopter
⛵ sailboat
🚢 ship
🚂 locomotive
🏠 house
🏢 office building
🏰 castle
⛺ tent
🗼 Tokyo tower
🗽 Statue of Liberty
🌋 volcano
""",
    ),
    (
        "objects",
        "lightbulb",
        "Objects",
        """
⌚ watch
📱 mobile phone
💻 laptop
💾 floppy disk
💿 optical disk
📷 camera
📹 video camera
🎥 movie camera
📺 television
📻 radio
⏰ alarm clock
⏳ hourglass not done
🔋 battery
🔌 electric plug
💡 light bulb
🔦 flashlight
💰 money bag
💳 credit card
💎 gem stone
🔧 wrench
🔨 hammer
🧰 toolbox
🔩 nut and bolt
🧲 magnet
🔬 microscope
🔭 telescope
💊 pill
💉 syringe
🔑 key
🔒 locked
🔓 unlocked
🔔 bell
📌 pushpin
📎 paperclip
📝 memo
📖 open book
📚 books
📓 notebook
📒 ledger
📅 calendar
📆 tear-off calendar
📁 file folder
📂 open file folder
📄 page facing up
📊 bar chart
📈 chart increasing
📉 chart decreasing
📋 clipboard
📧 e-mail
📨 incoming envelope
📦 package
🔍 magnifying glass tilted left
🔎 magnifying glass tilted right
🎁 wrapped gift
🎈 balloon
🎉 party popper
🎊 confetti ball
🧪 test tube
🧬 dna
🧹 broom
🧺 basket
🛒 shopping cart
""",
    ),
    (
        "symbols",
        "heart",
        "Symbols",
        """
💙 blue heart
💚 green heart
💛 yellow heart
🧡 orange heart
💜 purple heart
🖤 black heart
🤍 white heart
🤎 brown heart
💔 broken heart
💕 two hearts
💖 sparkling heart
💗 growing heart
💯 hundred points
✅ check mark button
❌ cross mark
❓ red question mark
❗ red exclamation mark
⭕ hollow red circle
🔴 red circle
🟠 orange circle
🟡 yellow circle
🟢 green circle
🔵 blue circle
🟣 purple circle
⚫ black circle
⚪ white circle
🟥 red square
🟧 orange square
🟨 yellow square
🟩 green square
🟦 blue square
🟪 purple square
⬛ black large square
⬜ white large square
🔶 large orange diamond
🔷 large blue diamond
➕ plus
➖ minus
➗ divide
🔁 repeat button
🔀 shuffle tracks button
⏩ fast-forward button
⏪ fast reverse button
🔊 speaker high volume
🔇 muted speaker
🚫 prohibited
🆕 NEW button
🆗 OK button
🆒 COOL button
🔝 TOP arrow
🏁 chequered flag
🚩 triangular flag
🌐 globe with meridians
💬 speech balloon
💭 thought balloon
💤 ZZZ
""",
    ),
)


def _parse(raw: str) -> tuple[tuple[str, str], ...]:
    return tuple((glyph, name) for glyph, _, name in (line.partition(" ") for line in raw.strip().splitlines()))


# (key, icon, title, ((emoji, name), ...))
CATEGORIES = tuple((key, icon, title, _parse(raw)) for key, icon, title, raw in _RAW)
EMOJI = frozenset(glyph for *_, items in CATEGORIES for glyph, _ in items)
