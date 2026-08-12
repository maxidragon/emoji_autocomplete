#!/usr/bin/env python3
"""Generate emoji-data.js for the emoji autocomplete extension.

Two sources are merged:
  1. Unicode names from the stdlib `unicodedata` table (broad coverage,
     shortcodes like `loudly_crying_face`).
  2. A curated Discord/GitHub-style alias map (`sob`, `joy`, `+1`, ...) which
     also defines the popularity ranking used by the autocomplete.
"""

import json
import re
import sys
import unicodedata

# Codepoint ranges that are (almost) entirely emoji. Unassigned codepoints in
# these ranges raise from unicodedata.name() and are skipped.
RANGES = [
    (0x1F004, 0x1F004), (0x1F0CF, 0x1F0CF),
    (0x1F170, 0x1F171), (0x1F17E, 0x1F17F), (0x1F18E, 0x1F18E),
    (0x1F191, 0x1F19A), (0x1F201, 0x1F202), (0x1F21A, 0x1F21A),
    (0x1F22F, 0x1F22F), (0x1F232, 0x1F23A), (0x1F250, 0x1F251),
    (0x1F300, 0x1F5FF),
    (0x1F600, 0x1F64F),
    (0x1F680, 0x1F6FC),
    (0x1F7E0, 0x1F7EB), (0x1F7F0, 0x1F7F0),
    (0x1F90C, 0x1F9FF),
    (0x1FA70, 0x1FAFF),
]

# Emoji below U+1F000 need an explicit allow-list: their blocks are full of
# non-emoji symbols, and they need U+FE0F to render in emoji presentation.
LEGACY = """
00A9 00AE 203C 2049 2122 2139 2194 2195 2196 2197 2198 2199 21A9 21AA
231A 231B 2328 23CF 23E9 23EA 23EB 23EC 23ED 23EE 23EF 23F0 23F1 23F2 23F3
24C2 25AA 25AB 25B6 25C0 25FB 25FC 25FD 25FE
2600 2601 2602 2603 2604 260E 2611 2614 2615 2618 261D 2620 2622 2623 2626
262A 262E 262F 2638 2639 263A 2640 2642 2648 2649 264A 264B 264C 264D 264E
264F 2650 2651 2652 2653 265F 2660 2663 2665 2666 2668 267B 267E 267F
2692 2693 2694 2695 2696 2697 2699 269B 269C 26A0 26A1 26A7 26AA 26AB
26B0 26B1 26BD 26BE 26C4 26C5 26C8 26CE 26CF 26D1 26D3 26D4 26E9 26EA
26F0 26F1 26F2 26F3 26F4 26F5 26F7 26F8 26F9 26FA 26FD
2702 2705 2708 2709 270A 270B 270C 270D 270F 2712 2714 2716 271D 2721 2728
2733 2734 2744 2747 274C 274E 2753 2754 2755 2757 2763 2764
2795 2796 2797 27A1 27B0 27BF
2934 2935 2B05 2B06 2B07 2B1B 2B1C 2B50 2B55
3030 303D 3297 3299
"""

# Shortcode -> emoji. Order matters: it becomes the popularity ranking.
CURATED = """
joy 😂 | sob 😭 | heart ❤️ | thumbsup 👍 | fire 🔥 | skull 💀 | pray 🙏 |
smile 😄 | smiley 😃 | grin 😁 | grinning 😀 | laughing 😆 | satisfied 😆 |
sweat_smile 😅 | rofl 🤣 | slight_smile 🙂 | upside_down 🙃 | wink 😉 |
blush 😊 | innocent 😇 | heart_eyes 😍 | star_struck 🤩 | kissing_heart 😘 |
kissing 😗 | kissing_smiling_eyes 😙 | kissing_closed_eyes 😚 | relaxed ☺️ |
yum 😋 | stuck_out_tongue 😛 | stuck_out_tongue_winking_eye 😜 |
zany_face 🤪 | stuck_out_tongue_closed_eyes 😝 | money_mouth 🤑 |
hugs 🤗 | hand_over_mouth 🤭 | shushing_face 🤫 | thinking 🤔 |
zipper_mouth 🤐 | raised_eyebrow 🤨 | neutral_face 😐 | expressionless 😑 |
no_mouth 😶 | smirk 😏 | unamused 😒 | roll_eyes 🙄 | grimacing 😬 |
lying_face 🤥 | relieved 😌 | pensive 😔 | sleepy 😪 | drooling_face 🤤 |
sleeping 😴 | mask 😷 | face_with_thermometer 🤒 | face_with_head_bandage 🤕 |
nauseated_face 🤢 | vomiting 🤮 | sneezing_face 🤧 | hot_face 🥵 |
cold_face 🥶 | woozy_face 🥴 | dizzy_face 😵 | exploding_head 🤯 |
cowboy_hat_face 🤠 | partying_face 🥳 | disguised_face 🥸 | sunglasses 😎 |
nerd_face 🤓 | monocle_face 🧐 | confused 😕 | worried 😟 | slightly_frowning_face 🙁 |
frowning_face ☹️ | open_mouth 😮 | hushed 😯 | astonished 😲 | flushed 😳 |
pleading_face 🥺 | frowning 😦 | anguished 😧 | fearful 😨 | cold_sweat 😰 |
disappointed_relieved 😥 | cry 😢 | scream 😱 | confounded 😖 | persevere 😣 |
disappointed 😞 | sweat 😓 | weary 😩 | tired_face 😫 | yawning_face 🥱 |
triumph 😤 | rage 😡 | pout 😡 | angry 😠 | cursing_face 🤬 | smiling_imp 😈 |
imp 👿 | skull_and_crossbones ☠️ | poop 💩 | hankey 💩 | shit 💩 |
clown_face 🤡 | japanese_ogre 👹 | japanese_goblin 👺 | ghost 👻 | alien 👽 |
space_invader 👾 | robot 🤖 | smiley_cat 😺 | smile_cat 😸 | joy_cat 😹 |
heart_eyes_cat 😻 | smirk_cat 😼 | kissing_cat 😽 | scream_cat 🙀 |
crying_cat_face 😿 | pouting_cat 😾 | see_no_evil 🙈 | hear_no_evil 🙉 |
speak_no_evil 🙊 | kiss 💋 | love_letter 💌 | cupid 💘 | gift_heart 💝 |
sparkling_heart 💖 | heartpulse 💗 | heartbeat 💓 | revolving_hearts 💞 |
two_hearts 💕 | heart_decoration 💟 | heart_exclamation ❣️ | broken_heart 💔 |
heart_on_fire ❤️‍🔥 | mending_heart ❤️‍🩹 | orange_heart 🧡 | yellow_heart 💛 |
green_heart 💚 | blue_heart 💙 | purple_heart 💜 | brown_heart 🤎 |
black_heart 🖤 | white_heart 🤍 | 100 💯 | anger 💢 | boom 💥 | collision 💥 |
dizzy 💫 | sweat_drops 💦 | dash 💨 | hole 🕳️ | bomb 💣 | speech_balloon 💬 |
thought_balloon 💭 | zzz 💤 | wave 👋 | raised_back_of_hand 🤚 |
raised_hand_with_fingers_splayed 🖐️ | raised_hand ✋ | vulcan_salute 🖖 |
ok_hand 👌 | pinching_hand 🤏 | v ✌️ | crossed_fingers 🤞 | love_you_gesture 🤟 |
metal 🤘 | call_me_hand 🤙 | point_left 👈 | point_right 👉 | point_up_2 👆 |
middle_finger 🖕 | fu 🖕 | point_down 👇 | point_up ☝️ | +1 👍 | -1 👎 |
thumbsdown 👎 | fist ✊ | fist_raised ✊ | punch 👊 | facepunch 👊 |
fist_oncoming 👊 | fist_left 🤛 | fist_right 🤜 | clap 👏 | raised_hands 🙌 |
open_hands 👐 | palms_up_together 🤲 | handshake 🤝 | writing_hand ✍️ |
nail_care 💅 | selfie 🤳 | muscle 💪 | mechanical_arm 🦾 | mechanical_leg 🦿 |
leg 🦵 | foot 🦶 | ear 👂 | ear_with_hearing_aid 🦻 | nose 👃 | brain 🧠 |
anatomical_heart 🫀 | lungs 🫁 | tooth 🦷 | bone 🦴 | eyes 👀 | eye 👁️ |
tongue 👅 | lips 👄 | baby 👶 | child 🧒 | boy 👦 | girl 👧 | adult 🧑 |
man 👨 | woman 👩 | older_adult 🧓 | older_man 👴 | older_woman 👵 |
crown 👑 | ring 💍 | gem 💎 | lipstick 💄 | fire_extinguisher 🧯 |
star ⭐ | star2 🌟 | sparkles ✨ | zap ⚡ | snowflake ❄️ | sunny ☀️ |
cloud ☁️ | umbrella ☂️ | rainbow 🌈 | crescent_moon 🌙 | ocean 🌊 |
droplet 💧 | tada 🎉 | confetti_ball 🎊 | balloon 🎈 | gift 🎁 | birthday 🎂 |
cake 🍰 | rocket 🚀 | trophy 🏆 | medal 🏅 | first_place 🥇 | second_place 🥈 |
third_place 🥉 | soccer ⚽ | basketball 🏀 | football 🏈 | baseball ⚾ |
tennis 🎾 | 8ball 🎱 | video_game 🎮 | dart 🎯 | game_die 🎲 | joystick 🕹️ |
computer 💻 | keyboard ⌨️ | desktop_computer 🖥️ | printer 🖨️ | iphone 📱 |
telephone ☎️ | bulb 💡 | flashlight 🔦 | battery 🔋 | floppy_disk 💾 |
cd 💿 | dvd 📀 | camera 📷 | movie_camera 🎥 | tv 📺 | radio 📻 |
satellite 📡 | moneybag 💰 | dollar 💵 | credit_card 💳 | receipt 🧾 |
chart 💹 | hammer 🔨 | wrench 🔧 | screwdriver 🪛 | nut_and_bolt 🔩 |
gear ⚙️ | link 🔗 | chains ⛓️ | lock 🔒 | unlock 🔓 | key 🔑 | broom 🧹 |
magnet 🧲 | test_tube 🧪 | microscope 🔬 | telescope 🔭 | dna 🧬 | pill 💊 |
syringe 💉 | warning ⚠️ | no_entry ⛔ | no_entry_sign 🚫 | x ❌ | o ⭕ |
heavy_check_mark ✔️ | white_check_mark ✅ | ballot_box_with_check ☑️ |
heavy_multiplication_x ✖️ | heavy_plus_sign ➕ | heavy_minus_sign ➖ |
heavy_division_sign ➗ | question ❓ | grey_question ❔ | exclamation ❗ |
grey_exclamation ❕ | bangbang ‼️ | interrobang ⁉️ | wavy_dash 〰️ |
curly_loop ➰ | loop ➿ | eight_spoked_asterisk ✳️ |
eight_pointed_black_star ✴️ | sparkle ❇️ | copyright ©️ | registered ®️ |
tm ™️ | arrow_right ➡️ | arrow_left ⬅️ | arrow_up ⬆️ | arrow_down ⬇️ |
arrow_upper_right ↗️ | arrow_lower_right ↘️ | arrow_lower_left ↙️ |
arrow_upper_left ↖️ | arrow_up_down ↕️ | left_right_arrow ↔️ |
leftwards_arrow_with_hook ↩️ | arrow_right_hook ↪️ | arrow_heading_up ⤴️ |
arrow_heading_down ⤵️ | arrows_clockwise 🔃 | arrows_counterclockwise 🔄 |
back 🔙 | end 🔚 | on 🔛 | soon 🔜 | top 🔝 | recycle ♻️ | infinity ♾️ |
atom_symbol ⚛️ | radioactive ☢️ | biohazard ☣️ | peace_symbol ☮️ |
yin_yang ☯️ | six_pointed_star 🔯 | latin_cross ✝️ | new 🆕 | free 🆓 |
up 🆙 | cool 🆒 | ng 🆖 | ok 🆗 | sos 🆘 | vs 🆚 | abc 🔤 | abcd 🔡 |
capital_abcd 🔠 | symbols 🔣 | mag 🔍 | mag_right 🔎 | bell 🔔 | no_bell 🔕 |
mega 📣 | loudspeaker 📢 | speaker 🔈 | sound 🔉 | loud_sound 🔊 | mute 🔇 |
musical_note 🎵 | notes 🎶 | headphones 🎧 | microphone 🎤 | guitar 🎸 |
saxophone 🎷 | trumpet 🎺 | violin 🎻 | drum 🥁 | memo 📝 | pencil 📝 |
pencil2 ✏️ | page_facing_up 📄 | page_with_curl 📃 | bookmark_tabs 📑 |
bar_chart 📊 | chart_with_upwards_trend 📈 | chart_with_downwards_trend 📉 |
clipboard 📋 | pushpin 📌 | round_pushpin 📍 | paperclip 📎 | scissors ✂️ |
straight_ruler 📏 | triangular_ruler 📐 | books 📚 | book 📖 | notebook 📓 |
ledger 📒 | closed_book 📕 | green_book 📗 | blue_book 📘 | orange_book 📙 |
bookmark 🔖 | label 🏷️ | calendar 📆 | date 📅 | spiral_notepad 🗒️ |
card_index 📇 | file_folder 📁 | open_file_folder 📂 | card_file_box 🗃️ |
file_cabinet 🗄️ | wastebasket 🗑️ | envelope ✉️ | email 📧 | e-mail 📧 |
incoming_envelope 📨 | inbox_tray 📥 | outbox_tray 📤 | package 📦 |
mailbox 📫 | newspaper 📰 | house 🏠 | office 🏢 | hospital 🏥 | bank 🏦 |
hotel 🏨 | school 🏫 | department_store 🏬 | factory 🏭 | japanese_castle 🏯 |
european_castle 🏰 | statue_of_liberty 🗽 | tokyo_tower 🗼 | car 🚗 |
taxi 🚕 | blue_car 🚙 | bus 🚌 | truck 🚚 | ambulance 🚑 | fire_engine 🚒 |
police_car 🚓 | bike 🚲 | motorcycle 🏍️ | airplane ✈️ | helicopter 🚁 |
ship 🚢 | sailboat ⛵ | speedboat 🚤 | train 🚆 | bullettrain_side 🚄 |
metro 🚇 | tractor 🚜 | fuelpump ⛽ | traffic_light 🚦 | construction 🚧 |
earth_africa 🌍 | earth_americas 🌎 | earth_asia 🌏 | globe_with_meridians 🌐 |
milky_way 🌌 | sunrise 🌅 | city_sunset 🌇 | night_with_stars 🌃 |
bridge_at_night 🌉 | volcano 🌋 | mount_fuji 🗻 | camping 🏕️ |
beach_umbrella 🏖️ | desert 🏜️ | desert_island 🏝️ | national_park 🏞️ |
stadium 🏟️ | classical_building 🏛️ | cactus 🌵 | christmas_tree 🎄 |
evergreen_tree 🌲 | deciduous_tree 🌳 | palm_tree 🌴 | seedling 🌱 |
herb 🌿 | shamrock ☘️ | four_leaf_clover 🍀 | maple_leaf 🍁 |
fallen_leaf 🍂 | leaves 🍃 | mushroom 🍄 | ear_of_rice 🌾 | bouquet 💐 |
tulip 🌷 | rose 🌹 | wilted_flower 🥀 | sunflower 🌻 | blossom 🌼 |
cherry_blossom 🌸 | hibiscus 🌺 | white_flower 💮 | dog 🐶 | cat 🐱 |
mouse 🐭 | hamster 🐹 | rabbit 🐰 | fox_face 🦊 | bear 🐻 | panda_face 🐼 |
koala 🐨 | tiger 🐯 | lion 🦁 | cow 🐮 | pig 🐷 | frog 🐸 | monkey_face 🐵 |
monkey 🐒 | chicken 🐔 | penguin 🐧 | bird 🐦 | baby_chick 🐤 |
hatching_chick 🐣 | hatched_chick 🐥 | duck 🦆 | eagle 🦅 | owl 🦉 | bat 🦇 |
wolf 🐺 | boar 🐗 | horse 🐴 | unicorn 🦄 | bee 🐝 | honeybee 🐝 | bug 🐛 |
butterfly 🦋 | snail 🐌 | beetle 🪲 | ant 🐜 | spider 🕷️ | scorpion 🦂 |
turtle 🐢 | snake 🐍 | lizard 🦎 | t_rex 🦖 | sauropod 🦕 | octopus 🐙 |
squid 🦑 | shrimp 🦐 | crab 🦀 | fish 🐟 | tropical_fish 🐠 | blowfish 🐡 |
dolphin 🐬 | whale 🐳 | whale2 🐋 | shark 🦈 | crocodile 🐊 | tiger2 🐅 |
leopard 🐆 | zebra 🦓 | gorilla 🦍 | elephant 🐘 | rhinoceros 🦏 | camel 🐫 |
giraffe 🦒 | kangaroo 🦘 | ox 🐂 | cow2 🐄 | racehorse 🐎 | pig2 🐖 | ram 🐏 |
sheep 🐑 | goat 🐐 | deer 🦌 | dog2 🐕 | poodle 🐩 | service_dog 🦮 | cat2 🐈 |
rooster 🐓 | turkey 🦃 | peacock 🦚 | parrot 🦜 | swan 🦢 | flamingo 🦩 |
dove 🕊️ | rabbit2 🐇 | raccoon 🦝 | skunk 🦨 | badger 🦡 | beaver 🦫 |
otter 🦦 | sloth 🦥 | mouse2 🐁 | rat 🐀 | chipmunk 🐿️ | hedgehog 🦔 |
paw_prints 🐾 | feet 🐾 | dragon 🐉 | dragon_face 🐲 | eggplant 🍆 |
peach 🍑 | banana 🍌 | pizza 🍕 | hamburger 🍔 | fries 🍟 | hotdog 🌭 |
taco 🌮 | burrito 🌯 | sushi 🍣 | ramen 🍜 | spaghetti 🍝 | curry 🍛 |
rice 🍚 | bento 🍱 | coffee ☕ | tea 🍵 | beer 🍺 | beers 🍻 | wine_glass 🍷 |
cocktail 🍸 | tropical_drink 🍹 | champagne 🍾 | clinking_glasses 🥂 |
tumbler_glass 🥃 | cup_with_straw 🥤 | milk_glass 🥛 | popcorn 🍿 |
doughnut 🍩 | cookie 🍪 | chocolate_bar 🍫 | candy 🍬 | lollipop 🍭 |
honey_pot 🍯 | ice_cream 🍨 | icecream 🍦 | shaved_ice 🍧 | pie 🥧 |
cupcake 🧁 | apple 🍎 | green_apple 🍏 | tangerine 🍊 | lemon 🍋 |
watermelon 🍉 | grapes 🍇 | strawberry 🍓 | melon 🍈 | cherries 🍒 |
pineapple 🍍 | mango 🥭 | coconut 🥥 | kiwi_fruit 🥝 | tomato 🍅 |
avocado 🥑 | corn 🌽 | hot_pepper 🌶️ | cucumber 🥒 | broccoli 🥦 |
carrot 🥕 | potato 🥔 | onion 🧅 | garlic 🧄 | bread 🍞 | croissant 🥐 |
pretzel 🥨 | cheese 🧀 | egg 🥚 | fried_egg 🍳 | bacon 🥓 | poultry_leg 🍗 |
meat_on_bone 🍖 | salad 🥗 | sandwich 🥪 | canned_food 🥫 | soap 🧼 |
sponge 🧽 | toilet 🚽 | shower 🚿 | bathtub 🛁 | bed 🛏️ | couch_and_lamp 🛋️ |
door 🚪 | window 🪟 | mirror 🪞 | chair 🪑 | teddy_bear 🧸 | nesting_dolls 🪆 |
crystal_ball 🔮 | magic_wand 🪄 | performing_arts 🎭 | art 🎨 |
circus_tent 🎪 | ticket 🎫 | tickets 🎟️ | film_projector 📽️ | clapper 🎬 |
1234 🔢 | hourglass ⌛ | hourglass_flowing_sand ⏳ | watch ⌚ |
alarm_clock ⏰ | stopwatch ⏱️ | timer_clock ⏲️ | clock1 🕐 |
"""

# Country flags: `flag_xx` from regional indicator pairs, plus a search alias.
FLAGS = """
us United_States | gb United_Kingdom | uk:gb United_Kingdom | eu European_Union |
pl Poland | de Germany | fr France | es Spain | it Italy | pt Portugal |
nl Netherlands | be Belgium | ch Switzerland | at Austria | se Sweden |
no Norway | dk Denmark | fi Finland | is Iceland | ie Ireland | cz Czechia |
sk Slovakia | hu Hungary | ro Romania | bg Bulgaria | gr Greece | hr Croatia |
si Slovenia | rs Serbia | ua Ukraine | ru Russia | by Belarus | lt Lithuania |
lv Latvia | ee Estonia | tr Turkey | il Israel | sa Saudi_Arabia |
ae United_Arab_Emirates | eg Egypt | za South_Africa | ng Nigeria |
ke Kenya | ma Morocco | gh Ghana | et Ethiopia | ca Canada | mx Mexico |
br Brazil | ar Argentina | cl Chile | co Colombia | pe Peru | ve Venezuela |
uy Uruguay | cu Cuba | cn China | jp Japan | kr South_Korea |
kp North_Korea | in India | pk Pakistan | bd Bangladesh | id Indonesia |
th Thailand | vn Vietnam | ph Philippines | my Malaysia | sg Singapore |
au Australia | nz New_Zealand | tw Taiwan | hk Hong_Kong | np Nepal |
lk Sri_Lanka | ir Iran | iq Iraq | af Afghanistan | sy Syria | jo Jordan |
lb Lebanon | qa Qatar | kw Kuwait | kz Kazakhstan | uz Uzbekistan |
ge Georgia | am Armenia | az Azerbaijan | md Moldova | al Albania |
mk North_Macedonia | ba Bosnia_and_Herzegovina | me Montenegro | cy Cyprus |
mt Malta | lu Luxembourg | li Liechtenstein | mc Monaco | ad Andorra |
sm San_Marino | va Vatican_City | pa Panama | cr Costa_Rica | gt Guatemala |
do Dominican_Republic | jm Jamaica | ec Ecuador | bo Bolivia | py Paraguay
"""

# Extra shortcode-only aliases for a handful of Unicode-derived names that are
# awkward to type but commonly wanted.
EXTRA_ALIASES = {
    "moon": "🌙",
    "full_moon": "🌕",
    "new_moon": "🌑",
    "sun_with_face": "🌞",
    "moon_with_face": "🌛",
    "stars": "🌠",
    "sparkler": "🎇",
    "fireworks": "🎆",
    "flags": "🎏",
    "ribbon": "🎀",
    "santa": "🎅",
    "mrs_claus": "🤶",
    "snowman": "⛄",
    "snowman_with_snow": "☃️",
    "jack_o_lantern": "🎃",
    "trident": "🔱",
    "beginner": "🔰",
    "id": "🆔",
    "cinema": "🎦",
    "signal_strength": "📶",
    "vibration_mode": "📳",
    "mobile_phone_off": "📴",
    "no_mobile_phones": "📵",
    "underage": "🔞",
    "wc": "🚾",
    "baggage_claim": "🛄",
    "customs": "🛃",
    "passport_control": "🛂",
    "left_luggage": "🛅",
    "children_crossing": "🚸",
    "no_bicycles": "🚳",
    "no_smoking": "🚭",
    "smoking": "🚬",
    "put_litter_in_its_place": "🚮",
    "do_not_litter": "🚯",
    "non-potable_water": "🚱",
    "potable_water": "🚰",
    "no_pedestrians": "🚷",
    "arrows_counterclockwise_open": "🔄",
    "twisted_rightwards_arrows": "🔀",
    "repeat": "🔁",
    "repeat_one": "🔂",
    "arrow_forward": "▶️",
    "arrow_backward": "◀️",
    "fast_forward": "⏩",
    "rewind": "⏪",
    "play_or_pause_button": "⏯️",
    "pause_button": "⏸️",
    "stop_button": "⏹️",
    "record_button": "⏺️",
    "eject_button": "⏏️",
    "next_track_button": "⏭️",
    "previous_track_button": "⏮️",
    "arrow_double_up": "⏫",
    "arrow_double_down": "⏬",
    "small_red_triangle": "🔺",
    "small_red_triangle_down": "🔻",
    "red_circle": "🔴",
    "large_blue_circle": "🔵",
    "white_circle": "⚪",
    "black_circle": "⚫",
    "red_square": "🟥",
    "green_square": "🟩",
    "blue_square": "🟦",
    "yellow_square": "🟨",
    "orange_square": "🟧",
    "purple_square": "🟪",
    "brown_square": "🟫",
    "black_large_square": "⬛",
    "white_large_square": "⬜",
    "large_orange_diamond": "🔶",
    "large_blue_diamond": "🔷",
    "small_orange_diamond": "🔸",
    "small_blue_diamond": "🔹",
    "diamond_shape_with_a_dot_inside": "💠",
    "checkered_flag": "🏁",
    "triangular_flag_on_post": "🚩",
    "crossed_flags": "🎌",
    "black_flag": "🏴",
    "white_flag": "🏳️",
    "rainbow_flag": "🏳️‍🌈",
    "transgender_flag": "🏳️‍⚧️",
    "pirate_flag": "🏴‍☠️",
}


def slug(name: str) -> str:
    s = name.lower()
    s = s.replace("&", "and")
    s = re.sub(r"[^a-z0-9]+", "_", s)
    return s.strip("_")


def build():
    # shortcode -> emoji, and emoji -> ordered list of shortcodes
    codes = {}
    order = {}  # shortcode -> rank (lower = more popular)
    rank = 0

    def add(code, emoji):
        nonlocal rank
        if not code or code in codes:
            return
        codes[code] = emoji
        order[code] = rank
        rank += 1

    # 1. curated aliases (highest ranking)
    for entry in CURATED.replace("\n", " ").split("|"):
        entry = entry.strip()
        if not entry:
            continue
        parts = entry.split()
        if len(parts) != 2:
            print(f"!! malformed curated entry: {entry!r}", file=sys.stderr)
            continue
        add(parts[0], parts[1])

    # 2. flags
    for entry in FLAGS.replace("\n", " ").split("|"):
        entry = entry.strip()
        if not entry:
            continue
        code, country = entry.split()
        alias = None
        if ":" in code:
            code, target = code.split(":")
            flag = "".join(chr(0x1F1E6 + ord(c) - ord("a")) for c in target)
        else:
            flag = "".join(chr(0x1F1E6 + ord(c) - ord("a")) for c in code)
        add(f"flag_{code}", flag)
        add(slug(country), flag)
        if alias:
            add(alias, flag)

    # 3. extra aliases
    for code, emoji in EXTRA_ALIASES.items():
        add(code, emoji)

    # 4. Unicode-derived names
    derived = 0
    for lo, hi in RANGES:
        for cp in range(lo, hi + 1):
            ch = chr(cp)
            try:
                name = unicodedata.name(ch)
            except ValueError:
                continue
            if name.startswith(("REGIONAL INDICATOR", "VARIATION SELECTOR", "TAG ")):
                continue
            code = slug(name)
            if code not in codes:
                add(code, ch)
                derived += 1

    for cp_hex in LEGACY.split():
        cp = int(cp_hex, 16)
        ch = chr(cp)
        try:
            name = unicodedata.name(ch)
        except ValueError:
            continue
        emoji = ch + "️"
        code = slug(name)
        if code not in codes:
            add(code, emoji)
            derived += 1

    return codes, order, derived


def main():
    codes, order, derived = build()
    # Emit as a flat [shortcode, emoji] list sorted by rank so index == priority.
    items = sorted(codes.items(), key=lambda kv: order[kv[0]])
    payload = [[c, e] for c, e in items]

    out = (
        "// AUTO-GENERATED by tools/gen_emoji.py — do not edit by hand.\n"
        "// Flat [shortcode, emoji] pairs, ordered by popularity (index = rank).\n"
        "self.EMOJI_PAIRS = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    sys.stdout.write(out)
    print(
        f"generated {len(payload)} shortcodes ({derived} from Unicode names)",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
