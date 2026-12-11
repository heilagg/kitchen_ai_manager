"""Shared kitchen knowledge loaded into the graph by `manage.py seed_graph`.

Kept as compact tables so it is easy to review and extend.
"""

# 14 major food allergens (EU list). keywords are a safety net for ingredient
# names that do not match a graph Ingredient (lowercase substrings, EN + RU).
ALLERGENS = {
    "Gluten": ["wheat", "flour", "bread", "pasta", "spaghetti", "noodle", "barley", "rye", "couscous",
               "мука", "хлеб", "макарон", "спагетти", "лапш", "пшени", "ячмен", "рожь", "булгур"],
    "Crustaceans": ["shrimp", "prawn", "crab", "lobster", "креветк", "краб", "омар"],
    "Eggs": ["egg", "яйц", "яйко", "яичн"],
    "Fish": ["fish", "salmon", "tuna", "cod", "trout", "рыб", "лосос", "тунец", "семг", "сёмг", "треск", "форел"],
    "Peanuts": ["peanut", "арахис"],
    "Soybeans": ["soy", "tofu", "edamame", "соев", "тофу", "соя"],
    "Milk": ["milk", "cheese", "butter", "cream", "yogurt", "yoghurt", "kefir", "ghee", "молок", "сыр",
             "сливоч", "сливк", "сметан", "кефир", "йогурт", "творог", "брынз"],
    "Tree nuts": ["walnut", "almond", "hazelnut", "pine nut", "cashew", "pistachio", "pecan", "macadamia",
                  "pesto", "орех", "миндал", "фундук", "кешью", "фисташ", "песто"],
    "Celery": ["celery", "сельдере"],
    "Mustard": ["mustard", "горчиц"],
    "Sesame": ["sesame", "tahini", "кунжут", "тахин"],
    "Sulphites": ["wine", "sulphite", "sulfite", "вино", "винн"],
    "Lupin": ["lupin", "люпин"],
    "Molluscs": ["squid", "mussel", "clam", "oyster", "octopus", "кальмар", "мидии", "мидия", "устриц", "осьминог"],
}

DIETS = ["Vegetarian", "Vegan", "Pescatarian", "Gluten-free", "Dairy-free", "Halal"]

# name | synonyms (EN/RU, comma separated) | category | allergens (+) | staple (S) | grams per piece
_INGREDIENTS = """
Potato | potatoes, картофель, картошка, картофелина | vegetable | | | 150
Onion | onions, yellow onion, red onion, лук, луковица, репчатый лук, лук репчатый | vegetable | | | 110
Garlic | garlic clove, чеснок | vegetable | | | 5
Carrot | carrots, морковь, морковка | vegetable | | | 80
Tomato | tomatoes, cherry tomatoes, помидор, помидоры, томат, томаты, черри | vegetable | | | 120
Cucumber | cucumbers, огурец, огурцы | vegetable | | | 120
Bell pepper | sweet pepper, paprika pepper, болгарский перец, сладкий перец, перец болгарский | vegetable | | | 150
Cabbage | white cabbage, капуста, белокочанная капуста | vegetable | | | 1000
Beetroot | beet, beets, свекла, свёкла | vegetable | | | 150
Zucchini | courgette, кабачок, кабачки, цукини | vegetable | | | 250
Eggplant | aubergine, баклажан, баклажаны | vegetable | | | 250
Spinach | baby spinach, шпинат | vegetable | | |
Broccoli | брокколи | vegetable | | | 400
Cauliflower | цветная капуста | vegetable | | | 600
Mushrooms | champignons, mushroom, грибы, шампиньоны | vegetable | | | 20
Green onion | spring onion, scallion, зеленый лук, зелёный лук | herb | | |
Dill | укроп | herb | | |
Parsley | петрушка | herb | | |
Cilantro | coriander leaves, кинза, кориандр | herb | | |
Basil | базилик | herb | | |
Lettuce | salad leaves, салат, листья салата, айсберг | vegetable | | |
Celery | celery stalk, сельдерей | vegetable | Celery | | 60
Pumpkin | squash, тыква | vegetable | | |
Radish | редис, редиска | vegetable | | |
Corn | sweet corn, кукуруза | vegetable | | |
Green peas | peas, зеленый горошек, горошек | vegetable | | |
Avocado | авокадо | fruit | | | 170
Lemon | lemon juice, лимон | fruit | | | 100
Chili pepper | chili, hot pepper, острый перец, чили | vegetable | | | 15
Apple | apples, яблоко, яблоки | fruit | | | 180
Banana | bananas, банан, бананы | fruit | | | 120
Orange | oranges, апельсин | fruit | | | 180
Raisins | изюм | fruit | | |
Dried apricots | курага | fruit | | |
Berries | frozen berries, strawberries, blueberries, ягоды, клубника, черника, малина | fruit | | |
Rice | long grain rice, рис | grain | | |
Buckwheat | гречка, гречневая крупа | grain | | |
Oats | oatmeal, rolled oats, овсянка, овсяные хлопья, геркулес | grain | Gluten | |
Pasta | spaghetti, penne, macaroni, макароны, паста, спагетти | grain | Gluten | |
Wheat flour | flour, all-purpose flour, мука, пшеничная мука | baking | Gluten | |
Bread | white bread, loaf, хлеб, батон | grain | Gluten | | 30
Noodles | wheat noodles, лапша | grain | Gluten | |
Bulgur | булгур | grain | Gluten | |
Semolina | манка, манная крупа | grain | Gluten | |
Tortilla | lavash, flatbread, wrap, лаваш, тортилья | grain | Gluten | | 60
Lentils | red lentils, чечевица | legume | | |
Chickpeas | нут | legume | | |
Beans | kidney beans, фасоль | legume | | |
Milk | молоко | dairy | Milk | |
Butter | сливочное масло, масло сливочное | dairy | Milk | |
Cheese | hard cheese, cheddar, сыр, твердый сыр | dairy | Milk | |
Cottage cheese | tvorog, quark, творог | dairy | Milk | |
Sour cream | smetana, сметана | dairy | Milk | |
Kefir | кефир | dairy | Milk | |
Yogurt | greek yogurt, yoghurt, йогурт | dairy | Milk | |
Cream | heavy cream, сливки | dairy | Milk | |
Mozzarella | моцарелла | dairy | Milk | |
Parmesan | пармезан | dairy | Milk | |
Feta | brynza, фета, брынза | dairy | Milk | |
Eggs | egg, яйцо, яйца, яиц, куриные яйца | egg | Eggs | | 55
Mayonnaise | mayo, майонез | condiment | Eggs | |
Chicken breast | chicken fillet, куриная грудка, куриное филе, филе курицы | poultry | | | 250
Chicken | whole chicken, курица, цыпленок | poultry | | |
Chicken thighs | chicken legs, куриные бедра, окорочка, бедрышки | poultry | | | 150
Beef | говядина | meat | | |
Lamb | mutton, баранина | meat | | |
Ground beef | minced meat, mince, фарш, говяжий фарш | meat | | |
Horse meat | конина | meat | | |
Pork | свинина | pork | | |
Bacon | бекон | pork | | |
Sausage | sausages, колбаса, сосиски, сардельки | meat | | | 50
Salmon | лосось, семга, сёмга | fish | Fish | |
Tuna | canned tuna, тунец | fish | Fish | |
White fish | cod, pollock, треска, минтай, хек | fish | Fish | |
Shrimp | prawns, креветки | seafood | Crustaceans | |
Squid | кальмар, кальмары | seafood | Molluscs | |
Walnuts | walnut, грецкий орех, грецкие орехи | nut | Tree nuts | |
Almonds | almond, миндаль | nut | Tree nuts | |
Pine nuts | кедровые орехи | nut | Tree nuts | |
Hazelnuts | фундук | nut | Tree nuts | |
Peanuts | арахис | nut | Peanuts | |
Peanut butter | арахисовая паста, арахисовое масло | condiment | Peanuts | |
Sunflower seeds | семечки, подсолнечные семечки | seed | | |
Pumpkin seeds | тыквенные семечки | seed | | |
Sesame seeds | sesame, кунжут | seed | Sesame | |
Tahini | тахини | condiment | Sesame | |
Soy sauce | соевый соус | condiment | Soybeans+Gluten | |
Tofu | тофу | legume | Soybeans | |
Mustard | горчица | condiment | Mustard | |
Tomato paste | tomato puree, томатная паста | condiment | | |
Ketchup | кетчуп | condiment | | |
Vinegar | уксус | condiment | | S |
Honey | мед, мёд | sweet | | |
Pesto | basil pesto, песто | condiment | Tree nuts+Milk | |
Wine | white wine, red wine, вино | other | Sulphites | |
Coconut milk | кокосовое молоко | other | | |
Olive oil | оливковое масло | oil | | |
Vegetable oil | sunflower oil, oil, растительное масло, подсолнечное масло, масло | oil | | S |
Salt | соль | spice | | S |
Black pepper | pepper, ground pepper, черный перец, чёрный перец, перец | spice | | S |
Sugar | сахар | sweet | | S |
Paprika | ground paprika, паприка | spice | | S |
Cumin | zira, зира, кумин | spice | | S |
Bay leaf | лавровый лист | spice | | S |
Baking soda | сода | baking | | S |
Baking powder | разрыхлитель | baking | | S |
Cinnamon | корица | spice | | S |
Turmeric | куркума | spice | | S |
Starch | corn starch, крахмал | baking | | |
Cocoa | cocoa powder, какао | sweet | | |
Chocolate | dark chocolate, шоколад | sweet | Milk | |
Water | вода | other | | S |
"""


def _parse_ingredients():
    rows = []
    for line in _INGREDIENTS.strip().splitlines():
        name, syn, category, allergens, staple, piece = [part.strip() for part in line.split("|")]
        rows.append(
            {
                "name": name,
                "synonyms": [s.strip() for s in syn.split(",") if s.strip()],
                "category": category,
                "allergens": [a for a in allergens.split("+") if a],
                "is_staple": staple == "S",
                "piece_g": float(piece) if piece else None,
            }
        )
    return rows


INGREDIENTS = _parse_ingredients()

_MEAT = {"meat", "poultry", "pork"}
_EXPLICIT_VIOLATIONS = {
    "Honey": ["Vegan"],
    "Wine": ["Halal"],
}


def diet_violations(ingredient):
    """Which diets an ingredient violates, derived from category and allergens."""
    cat, allergens = ingredient["category"], set(ingredient["allergens"])
    out = set(_EXPLICIT_VIOLATIONS.get(ingredient["name"], []))
    if cat in _MEAT:
        out |= {"Vegetarian", "Vegan", "Pescatarian"}
    if cat in {"fish", "seafood"}:
        out |= {"Vegetarian", "Vegan"}
    if cat in {"dairy", "egg"} or allergens & {"Milk", "Eggs"}:
        out.add("Vegan")
    if cat == "pork":
        out.add("Halal")
    if "Gluten" in allergens:
        out.add("Gluten-free")
    if "Milk" in allergens:
        out.add("Dairy-free")
    return sorted(out)


# substitute > original | ratio (grams of substitute per gram of original) | note
_SUBSTITUTES = """
Olive oil > Butter | 0.8 | for frying and baking; slightly different taste
Vegetable oil > Butter | 0.8 | for frying and most batters
Coconut milk > Butter | 0.8 | dairy-free, for baking
Yogurt > Milk | 1.0 | thin with a little water
Kefir > Milk | 1.0 | good for pancakes and batters
Coconut milk > Milk | 1.0 | dairy-free
Water > Milk | 1.0 | for batters, a bit less rich
Yogurt > Sour cream | 1.0 | same tang, lighter
Kefir > Sour cream | 1.0 | thinner; good in dressings
Mayonnaise > Sour cream | 0.7 | for salad dressing only
Cream > Sour cream | 1.0 | add a few drops of lemon
Sour cream > Cream | 1.0 | add at the end, do not boil
Milk > Cream | 1.0 | plus a knob of butter; thinner sauce
Coconut milk > Cream | 1.0 | dairy-free creamy sauces
Sunflower seeds > Pine nuts | 1.0 | nut-free; toast them first
Pumpkin seeds > Pine nuts | 1.0 | nut-free; toast them first
Walnuts > Pine nuts | 1.0 | chop finely
Sunflower seeds > Walnuts | 1.0 | nut-free crunch
Pumpkin seeds > Walnuts | 1.0 | nut-free crunch
Almonds > Walnuts | 1.0 | similar texture
Hazelnuts > Walnuts | 1.0 | similar texture
Sunflower seeds > Almonds | 1.0 | nut-free crunch
Oats > Almonds | 1.0 | in crumbles and granola
Sunflower seeds > Peanuts | 1.0 | nut-free crunch
Tahini > Peanut butter | 1.0 | sesame instead of peanuts
Sunflower seeds > Hazelnuts | 1.0 | nut-free crunch
Banana > Eggs | 1.0 | in baking and pancakes: one banana per egg
Yogurt > Eggs | 1.0 | in batters: 60 g per egg
Oats > Wheat flour | 1.0 | blend into flour first
Buckwheat > Wheat flour | 1.0 | grind into flour; gluten-free
Starch > Wheat flour | 0.5 | for thickening sauces
Semolina > Wheat flour | 1.0 | in syrniki and casseroles
Noodles > Pasta | 1.0 | same cooking idea
Rice > Pasta | 0.8 | for one-pan dishes
Zucchini > Pasta | 1.5 | spiralized; gluten-free
Bulgur > Rice | 1.0 | cooks faster
Buckwheat > Rice | 1.0 | nuttier taste
Cauliflower > Rice | 1.5 | grated; low-carb
Rice > Buckwheat | 1.0 |
Rice > Bulgur | 1.0 | gluten-free
Tortilla > Bread | 1.0 | for sandwiches and wraps
Salt > Soy sauce | 0.15 | plus a pinch of sugar
Chicken thighs > Chicken breast | 1.0 | juicier, cook a bit longer
Tofu > Chicken breast | 1.0 | vegetarian
Chickpeas > Chicken breast | 1.0 | vegetarian
Chicken breast > Chicken | 1.0 |
Chicken thighs > Chicken | 1.0 |
Lamb > Beef | 1.0 | richer taste
Horse meat > Beef | 1.0 | traditional in Kazakh cuisine
Beef > Lamb | 1.0 |
Beef > Horse meat | 1.0 |
Lamb > Horse meat | 1.0 |
Chicken > Lamb | 1.0 | lighter; shorter cooking time
Lentils > Ground beef | 1.0 | vegetarian; cook lentils first
Chicken breast > Ground beef | 1.0 | mince it
Beef > Pork | 1.0 | halal option
Chicken > Pork | 1.0 | halal option
Sausage > Bacon | 1.0 |
Mushrooms > Bacon | 1.0 | vegetarian, fry until crisp
White fish > Salmon | 1.0 |
Tuna > Salmon | 1.0 |
Salmon > White fish | 1.0 |
Chicken breast > Shrimp | 1.0 | shellfish-free
Feta > Cheese | 1.0 |
Mozzarella > Cheese | 1.0 | melts well
Cheese > Parmesan | 1.0 |
Cheese > Mozzarella | 1.0 |
Cottage cheese > Feta | 1.0 | add salt
Tomato paste > Tomato | 0.2 | plus water
Tomato > Tomato paste | 5.0 | cook down longer
Ketchup > Tomato paste | 1.0 | sweeter
Vinegar > Lemon | 0.5 |
Sugar > Honey | 1.25 |
Honey > Sugar | 0.75 | vegan diets avoid honey
Green onion > Onion | 1.0 | milder
Sour cream > Mayonnaise | 1.0 |
Yogurt > Mayonnaise | 1.0 | lighter
Yogurt > Kefir | 1.0 | thin with water
Sour cream > Yogurt | 1.0 |
Kefir > Yogurt | 1.0 |
Parsley > Basil | 1.0 |
Parsley > Cilantro | 1.0 |
Parsley > Dill | 1.0 |
Sunflower seeds > Sesame seeds | 1.0 | sesame-free
Vegetable oil > Olive oil | 1.0 |
Olive oil > Vegetable oil | 1.0 |
Baking soda > Baking powder | 0.3 | plus a spoon of kefir or lemon juice
Pumpkin > Potato | 1.0 | sweeter
Spinach > Basil | 1.0 | in pesto
Chicken > Horse meat | 1.0 |
Lettuce > Spinach | 1.0 | in salads only
"""


def _parse_substitutes():
    rows = []
    for line in _SUBSTITUTES.strip().splitlines():
        pair, ratio, note = [part.strip() for part in line.split("|")]
        alt, original = [part.strip() for part in pair.split(">")]
        rows.append({"alt": alt, "original": original, "ratio": float(ratio), "note": note})
    return rows


SUBSTITUTES = _parse_substitutes()

PAIRS = [
    ("Tomato", "Basil"), ("Tomato", "Cucumber"), ("Tomato", "Mozzarella"), ("Potato", "Dill"),
    ("Potato", "Onion"), ("Potato", "Mushrooms"), ("Carrot", "Onion"), ("Beetroot", "Garlic"),
    ("Beetroot", "Sour cream"), ("Cabbage", "Carrot"), ("Spinach", "Garlic"), ("Spinach", "Feta"),
    ("Spinach", "Eggs"), ("Mushrooms", "Sour cream"), ("Mushrooms", "Onion"), ("Chicken breast", "Garlic"),
    ("Chicken breast", "Lemon"), ("Salmon", "Lemon"), ("Salmon", "Dill"), ("Lamb", "Cumin"),
    ("Lamb", "Carrot"), ("Beef", "Onion"), ("Rice", "Carrot"), ("Cottage cheese", "Sour cream"),
    ("Cottage cheese", "Raisins"), ("Apple", "Cinnamon"), ("Banana", "Oats"), ("Eggs", "Cheese"),
    ("Pasta", "Parmesan"), ("Pasta", "Garlic"), ("Eggplant", "Garlic"), ("Zucchini", "Garlic"),
    ("Cucumber", "Dill"), ("Cucumber", "Yogurt"), ("Avocado", "Lemon"), ("Pumpkin", "Cinnamon"),
    ("Lentils", "Carrot"), ("Broccoli", "Garlic"), ("Bell pepper", "Onion"), ("Shrimp", "Garlic"),
    ("Buckwheat", "Mushrooms"), ("Berries", "Yogurt"),
]

# id | title EN | title RU | minutes | servings | difficulty | kcal/serving
# ingredients: "Name grams" (prefix "?" = optional); steps: list
_RECIPES = [
    ("plov", "Plov (Uzbek-style pilaf)", "Плов", 90, 6, "medium", 620,
     "Rice 500, Lamb 600, Carrot 500, Onion 200, Vegetable oil 150, ?Garlic 40, Cumin 5, Salt 12",
     ["Heat the oil in a heavy pot and brown the lamb pieces on high heat.",
      "Add sliced onion, fry until golden, then add carrot cut into strips and fry 5 minutes.",
      "Add cumin and salt, pour water to cover, simmer 30 minutes (this is the zirvak).",
      "Spread washed rice on top, add water 1.5 cm above the rice, push in whole garlic heads.",
      "Cook on high heat until water is absorbed, then cover and steam on low heat 25 minutes. Mix and serve."]),
    ("lagman", "Lagman", "Лагман", 60, 4, "medium", 560,
     "Noodles 400, Beef 400, Bell pepper 150, Onion 100, Carrot 100, Tomato 200, Garlic 15, ?Radish 100, Vegetable oil 40, Cumin 3, Salt 8",
     ["Cut beef into thin strips and fry in hot oil.",
      "Add onion, carrot and bell pepper, fry 5 minutes.",
      "Add chopped tomatoes, garlic, cumin and salt; add a cup of water and simmer 25 minutes.",
      "Boil the noodles, drain.",
      "Serve noodles in bowls topped with the meat and vegetable sauce."]),
    ("beshbarmak", "Beshbarmak", "Бешбармак", 150, 6, "hard", 680,
     "Horse meat 500, Lamb 500, Wheat flour 400, Eggs 110, Onion 200, Black pepper 2, Salt 15, Water 150",
     ["Simmer the meat in salted water for about 2 hours, skimming the foam.",
      "Knead a stiff dough from flour, eggs, water and salt; rest 20 minutes.",
      "Roll the dough thin, cut into 8 cm squares and boil them in the meat broth.",
      "Slice onion into rings and pour a ladle of hot broth over it with black pepper.",
      "Lay the dough sheets on a big plate, top with sliced meat and onion; serve broth in cups."]),
    ("syrniki", "Syrniki (cottage cheese pancakes)", "Сырники", 25, 3, "easy", 380,
     "Cottage cheese 400, Eggs 55, Wheat flour 60, Sugar 30, Vegetable oil 30, ?Sour cream 100, Salt 1",
     ["Mash the cottage cheese with egg, sugar and a pinch of salt.",
      "Add flour and mix into a soft dough.",
      "Shape small thick patties and dust with flour.",
      "Fry in oil on medium heat 3-4 minutes per side until golden.",
      "Serve with sour cream, honey or jam."]),
    ("oladyi", "Oladyi (kefir pancakes)", "Оладьи на кефире", 30, 4, "easy", 340,
     "Kefir 500, Wheat flour 250, Eggs 55, Sugar 30, Baking soda 5, Vegetable oil 40, Salt 2",
     ["Warm the kefir slightly, beat in egg, sugar and salt.",
      "Stir in soda, then flour, to a thick batter. Rest 10 minutes.",
      "Spoon small pancakes onto a hot oiled pan.",
      "Fry until bubbles appear, flip and cook until golden."]),
    ("borsch", "Borsch", "Борщ", 90, 6, "medium", 290,
     "Beef 500, Beetroot 300, Cabbage 300, Potato 300, Carrot 100, Onion 100, Tomato paste 40, Garlic 10, Vinegar 10, ?Sour cream 120, Dill 10, Bay leaf 1, Salt 12",
     ["Simmer the beef in 2.5 l of water for 1 hour, skimming the foam.",
      "Fry onion and carrot, add grated beetroot, tomato paste and vinegar; stew 10 minutes.",
      "Add diced potato to the broth, after 10 minutes add shredded cabbage.",
      "Add the beetroot mix, bay leaf and garlic; cook 10 more minutes.",
      "Serve with sour cream and dill."]),
    ("manty", "Manty (steamed dumplings)", "Манты", 90, 5, "hard", 520,
     "Wheat flour 500, Lamb 500, Onion 400, ?Pumpkin 200, Water 220, Vegetable oil 20, Cumin 3, Black pepper 2, Salt 12",
     ["Knead dough from flour, water and salt; rest 30 minutes.",
      "Finely chop lamb and onion (and pumpkin), season with cumin, pepper, salt.",
      "Roll the dough thin, cut 10 cm squares, put filling in the middle and pinch the corners.",
      "Oil the steamer racks and steam the manty for 40-45 minutes.",
      "Serve with sour cream or butter."]),
    ("omelette", "Cheese omelette", "Омлет с сыром", 10, 1, "easy", 380,
     "Eggs 165, Milk 50, Cheese 40, Butter 10, ?Green onion 10, Salt 1",
     ["Beat eggs with milk and salt.",
      "Melt butter in a pan on medium heat and pour in the eggs.",
      "When the edges set, sprinkle cheese and green onion.",
      "Fold and serve."]),
    ("shakshuka", "Shakshuka", "Шакшука", 25, 2, "easy", 330,
     "Eggs 220, Tomato 400, Bell pepper 150, Onion 100, Garlic 10, Olive oil 20, Paprika 3, Cumin 2, Salt 3, ?Parsley 10",
     ["Fry onion and bell pepper in olive oil 5 minutes.",
      "Add garlic, paprika and cumin, then chopped tomatoes; simmer 10 minutes.",
      "Make wells and crack in the eggs. Cover and cook 5-7 minutes.",
      "Top with parsley and serve with bread."]),
    ("spinach_scramble", "Spinach and feta scrambled eggs", "Яичница со шпинатом и фетой", 10, 2, "easy", 290,
     "Eggs 220, Spinach 150, Feta 60, Garlic 5, Olive oil 15, Black pepper 1, Salt 1",
     ["Wilt spinach with garlic in olive oil for 2 minutes.",
      "Add beaten eggs and stir gently on low heat.",
      "Crumble in feta just before the eggs set. Season and serve."]),
    ("pesto_pasta", "Pasta with basil pesto", "Паста с песто", 20, 2, "easy", 610,
     "Pasta 200, Basil 40, Pine nuts 30, Parmesan 40, Olive oil 60, Garlic 5, Salt 3",
     ["Boil the pasta in salted water.",
      "Blend basil, pine nuts, parmesan, garlic and olive oil into pesto.",
      "Toss the drained pasta with pesto and a spoon of cooking water."]),
    ("spinach_pesto_pasta", "Spinach pesto pasta (nut-free)", "Паста со шпинатным песто без орехов", 20, 2, "easy", 560,
     "Pasta 200, Spinach 100, Sunflower seeds 30, Parmesan 40, Olive oil 50, Garlic 5, Lemon 20, Salt 3",
     ["Boil the pasta in salted water.",
      "Toast sunflower seeds in a dry pan.",
      "Blend spinach, seeds, parmesan, garlic, lemon juice and olive oil.",
      "Toss pasta with the pesto and serve."]),
    ("carbonara", "Pasta carbonara", "Паста карбонара", 20, 2, "medium", 690,
     "Pasta 200, Bacon 120, Eggs 110, Parmesan 50, Black pepper 2, Salt 3",
     ["Boil the pasta.", "Fry the bacon until crisp.",
      "Mix eggs with grated parmesan and lots of black pepper.",
      "Off the heat, toss hot pasta with bacon and the egg mix until creamy."]),
    ("chicken_rice", "Garlic chicken with rice", "Курица с чесноком и рисом", 35, 3, "easy", 520,
     "Chicken breast 500, Rice 250, Garlic 15, Lemon 50, Vegetable oil 30, Paprika 3, Salt 5, ?Parsley 10",
     ["Cook the rice.", "Cut chicken into pieces, season with paprika and salt.",
      "Fry chicken in oil 8-10 minutes, add garlic for the last minute.",
      "Squeeze lemon over, sprinkle parsley, serve with rice."]),
    ("chicken_soup", "Chicken noodle soup", "Куриный суп с лапшой", 50, 4, "easy", 260,
     "Chicken thighs 500, Noodles 100, Potato 200, Carrot 80, Onion 80, Dill 10, Bay leaf 1, Salt 10",
     ["Simmer chicken in 2 l of water 30 minutes, skim the foam.",
      "Add diced potato, carrot and onion; cook 10 minutes.",
      "Add noodles and bay leaf; cook until tender.", "Add dill and serve."]),
    ("buckwheat_mushrooms", "Buckwheat with mushrooms and onion", "Гречка с грибами и луком", 30, 3, "easy", 330,
     "Buckwheat 250, Mushrooms 300, Onion 120, Butter 20, Vegetable oil 20, Salt 5",
     ["Cook buckwheat in salted water (1:2) for 15 minutes.",
      "Fry onion and mushrooms in oil until golden.",
      "Mix with the buckwheat and butter."]),
    ("fried_potatoes", "Fried potatoes with onion and dill", "Жареная картошка с луком", 30, 3, "easy", 360,
     "Potato 800, Onion 120, Vegetable oil 60, Dill 10, Salt 6",
     ["Cut potatoes into sticks and dry them.",
      "Fry in hot oil without stirring for 7 minutes, then turn.",
      "Add onion, fry until golden and soft. Salt, add dill."]),
    ("mashed_cutlets", "Mashed potatoes with beef cutlets", "Пюре с котлетами", 45, 4, "medium", 590,
     "Ground beef 500, Potato 800, Onion 100, Eggs 55, Bread 40, Milk 150, Butter 30, Vegetable oil 30, Black pepper 1, Salt 8",
     ["Soak bread in a little milk; mix with mince, grated onion, egg, salt and pepper.",
      "Shape cutlets and fry 4-5 minutes per side, then cover and cook 10 minutes.",
      "Boil potatoes, mash with hot milk and butter."]),
    ("vinegret", "Vinegret salad", "Винегрет", 20, 4, "easy", 170,
     "Beetroot 300, Potato 300, Carrot 150, Cucumber 150, Onion 60, Green peas 100, Vegetable oil 40, Salt 4",
     ["Boil beetroot, potato and carrot until tender; cool.",
      "Dice all vegetables and pickled or fresh cucumber.",
      "Mix with peas, onion, oil and salt."]),
    ("olivier", "Olivier salad", "Оливье", 40, 6, "easy", 330,
     "Potato 400, Carrot 150, Eggs 220, Sausage 300, Cucumber 200, Green peas 200, Mayonnaise 200, Salt 4",
     ["Boil potatoes, carrots and eggs; cool and peel.",
      "Dice everything, including sausage and cucumbers.",
      "Mix with peas and mayonnaise, salt to taste."]),
    ("summer_salad", "Tomato and cucumber salad", "Летний салат", 10, 2, "easy", 120,
     "Tomato 300, Cucumber 250, Onion 40, Dill 10, Sour cream 60, Salt 3",
     ["Cut tomatoes and cucumbers.", "Add thin onion rings and dill.", "Dress with sour cream and salt."]),
    ("greek_salad", "Greek salad", "Греческий салат", 15, 2, "easy", 290,
     "Tomato 250, Cucumber 200, Bell pepper 120, Onion 40, Feta 100, Olive oil 30, Salt 2",
     ["Cut vegetables into large pieces.", "Top with feta.", "Dress with olive oil and salt."]),
    ("caesar", "Chicken Caesar salad", "Салат Цезарь с курицей", 25, 2, "medium", 480,
     "Chicken breast 250, Lettuce 150, Bread 60, Parmesan 30, Mayonnaise 50, Garlic 5, Lemon 15, Olive oil 20, Salt 2",
     ["Fry seasoned chicken breast and slice it.", "Toast bread cubes with garlic and oil.",
      "Mix mayonnaise with lemon juice and grated parmesan.",
      "Toss lettuce with dressing, top with chicken, croutons and parmesan."]),
    ("lentil_soup", "Red lentil soup", "Суп из красной чечевицы", 35, 4, "easy", 260,
     "Lentils 250, Carrot 100, Onion 100, Tomato paste 30, Garlic 10, Vegetable oil 30, Cumin 3, Lemon 30, Salt 6",
     ["Fry onion and carrot in oil, add garlic, cumin and tomato paste.",
      "Add lentils and 1.5 l water, simmer 20 minutes.", "Blend until smooth, add lemon juice and salt."]),
    ("pumpkin_soup", "Creamy pumpkin soup", "Тыквенный крем-суп", 40, 4, "easy", 210,
     "Pumpkin 800, Onion 100, Carrot 100, Cream 150, Butter 20, Pumpkin seeds 20, Salt 6",
     ["Fry onion and carrot in butter.", "Add diced pumpkin and water to cover; cook 20 minutes.",
      "Blend with cream, season, top with toasted pumpkin seeds."]),
    ("mushroom_soup", "Mushroom soup", "Грибной суп", 40, 4, "easy", 190,
     "Mushrooms 400, Potato 300, Onion 100, Carrot 80, Butter 20, Sour cream 80, Dill 10, Salt 8",
     ["Fry mushrooms, onion and carrot in butter.", "Add potato and 1.5 l water, cook 20 minutes.",
      "Serve with sour cream and dill."]),
    ("shchi", "Shchi (cabbage soup)", "Щи", 60, 5, "easy", 220,
     "Cabbage 500, Beef 400, Potato 300, Carrot 80, Onion 80, Tomato 150, Dill 10, Bay leaf 1, Salt 10",
     ["Simmer the beef 40 minutes.", "Add potato and shredded cabbage.",
      "Add fried onion, carrot and tomato; cook 15 minutes.", "Finish with dill."]),
    ("salmon_potatoes", "Baked salmon with potatoes", "Лосось с картофелем в духовке", 40, 2, "easy", 560,
     "Salmon 350, Potato 500, Lemon 50, Olive oil 30, Dill 10, Salt 4, Black pepper 1",
     ["Slice potatoes, toss with oil and salt, bake 20 minutes at 200C.",
      "Put salmon on top, season, add lemon slices; bake 15 minutes.", "Sprinkle with dill."]),
    ("fish_cutlets", "Fish cakes", "Рыбные котлеты", 35, 4, "medium", 300,
     "White fish 600, Onion 100, Eggs 55, Bread 50, Milk 60, Vegetable oil 40, Dill 10, Salt 6",
     ["Mince fish with onion and soaked bread.", "Add egg, dill and salt.", "Shape cakes and fry 4 minutes per side."]),
    ("shrimp_pasta", "Garlic shrimp pasta", "Паста с креветками и чесноком", 20, 2, "easy", 590,
     "Pasta 200, Shrimp 250, Garlic 15, Butter 30, Lemon 30, Parsley 10, Chili pepper 5, Salt 3",
     ["Boil the pasta.", "Fry shrimp in butter with garlic and chili for 3 minutes.",
      "Toss with pasta, lemon juice and parsley."]),
    ("chicken_stirfry", "Chicken and vegetable stir-fry", "Курица с овощами вок", 25, 3, "easy", 450,
     "Chicken breast 400, Bell pepper 150, Carrot 100, Broccoli 200, Soy sauce 40, Garlic 10, Vegetable oil 30, ?Sesame seeds 10, Rice 200",
     ["Cook rice.", "Stir-fry chicken strips in hot oil 5 minutes.",
      "Add vegetables and garlic, fry 4 minutes.", "Add soy sauce, sprinkle sesame, serve over rice."]),
    ("fried_rice", "Egg fried rice", "Жареный рис с яйцом", 20, 2, "easy", 470,
     "Rice 250, Eggs 110, Green peas 80, Carrot 60, Green onion 15, Soy sauce 30, Vegetable oil 25",
     ["Use cooked, cold rice.", "Scramble eggs in oil, push aside.",
      "Add carrot and peas, then rice; fry hot 3-4 minutes.", "Season with soy sauce and green onion."]),
    ("tofu_stirfry", "Tofu and broccoli stir-fry", "Тофу с брокколи", 20, 2, "easy", 380,
     "Tofu 300, Broccoli 250, Garlic 10, Soy sauce 30, Vegetable oil 25, Rice 150, Starch 10",
     ["Cook rice.", "Fry tofu cubes until golden.", "Add broccoli and garlic, then soy sauce mixed with starch."]),
    ("chickpea_curry", "Chickpea curry", "Карри из нута", 30, 3, "easy", 420,
     "Chickpeas 400, Coconut milk 400, Onion 100, Tomato 200, Garlic 10, Turmeric 3, Cumin 3, Vegetable oil 20, Rice 200, Salt 5",
     ["Fry onion and garlic with spices.", "Add tomato, chickpeas and coconut milk; simmer 15 minutes.",
      "Serve with rice."]),
    ("stuffed_peppers", "Stuffed peppers", "Фаршированные перцы", 70, 4, "medium", 410,
     "Bell pepper 600, Ground beef 400, Rice 100, Onion 100, Carrot 100, Tomato paste 40, Sour cream 80, Salt 8",
     ["Mix mince with half-cooked rice, onion and salt.", "Stuff the peppers.",
      "Stew in a sauce of fried carrot, tomato paste and water for 40 minutes.", "Serve with sour cream."]),
    ("zucchini_fritters", "Zucchini fritters", "Оладьи из кабачков", 25, 3, "easy", 230,
     "Zucchini 500, Eggs 55, Wheat flour 80, Garlic 5, Dill 10, Vegetable oil 40, Sour cream 80, Salt 4",
     ["Grate zucchini, salt, squeeze out water.", "Mix with egg, flour, garlic and dill.",
      "Fry spoonfuls 3 minutes per side. Serve with sour cream."]),
    ("eggplant_stew", "Eggplant and tomato stew", "Рагу из баклажанов", 40, 3, "easy", 200,
     "Eggplant 500, Tomato 300, Bell pepper 150, Onion 100, Garlic 10, Vegetable oil 40, Cilantro 10, Salt 5",
     ["Fry onion, then diced eggplant.", "Add pepper, tomato and garlic; stew 25 minutes.", "Finish with cilantro."]),
    ("cabbage_rolls_lazy", "Lazy cabbage rolls", "Ленивые голубцы", 50, 4, "easy", 380,
     "Cabbage 400, Ground beef 400, Rice 100, Onion 100, Eggs 55, Tomato paste 40, Sour cream 100, Salt 8",
     ["Mix shredded cabbage, mince, half-cooked rice, onion and egg.", "Shape patties and brown them.",
      "Stew 30 minutes in tomato paste, sour cream and water."]),
    ("oatmeal", "Oatmeal with banana", "Овсянка с бананом", 10, 1, "easy", 330,
     "Oats 60, Milk 200, Banana 120, ?Honey 10, ?Walnuts 15, Salt 1",
     ["Bring milk to a boil, add oats and salt.", "Cook 5 minutes, stirring.", "Top with sliced banana, honey and nuts."]),
    ("banana_pancakes", "Banana oat pancakes", "Банановые оладьи", 15, 2, "easy", 290,
     "Banana 240, Eggs 110, Oats 60, Vegetable oil 10, Cinnamon 1",
     ["Mash bananas, mix with eggs, oats and cinnamon.", "Fry small pancakes on a lightly oiled pan."]),
    ("cottage_casserole", "Cottage cheese casserole", "Творожная запеканка", 50, 4, "easy", 320,
     "Cottage cheese 500, Eggs 110, Semolina 60, Sugar 60, Sour cream 100, ?Raisins 50, Butter 10",
     ["Mix cottage cheese, eggs, sugar, semolina and sour cream; rest 15 minutes.",
      "Add raisins, pour into a buttered dish.", "Bake 35 minutes at 180C."]),
    ("bliny", "Thin pancakes (bliny)", "Блины", 40, 4, "medium", 300,
     "Milk 500, Wheat flour 200, Eggs 110, Sugar 25, Vegetable oil 30, Salt 2",
     ["Whisk eggs, sugar and salt, add half the milk and flour; whisk smooth.",
      "Add the rest of the milk and oil; rest 15 minutes.", "Fry thin pancakes on a hot pan."]),
    ("apple_charlotte", "Apple charlotte", "Шарлотка", 50, 6, "easy", 280,
     "Apple 500, Eggs 165, Sugar 150, Wheat flour 150, Cinnamon 2, Butter 10",
     ["Beat eggs with sugar until fluffy.", "Fold in flour.",
      "Put sliced apples in a buttered pan, pour batter over.", "Bake 35-40 minutes at 180C."]),
    ("tuna_sandwich", "Tuna sandwich", "Сэндвич с тунцом", 10, 2, "easy", 380,
     "Bread 120, Tuna 150, Mayonnaise 30, Cucumber 80, Lettuce 30, Salt 1",
     ["Mix tuna with mayonnaise.", "Layer on bread with cucumber and lettuce."]),
    ("cheese_toast", "Grilled cheese and tomato toast", "Горячие бутерброды с сыром", 10, 2, "easy", 330,
     "Bread 120, Cheese 80, Tomato 120, Butter 15",
     ["Butter the bread, top with tomato slices and cheese.", "Toast in a pan under a lid until the cheese melts."]),
    ("chicken_wrap", "Chicken wrap with vegetables", "Шаурма с курицей домашняя", 25, 2, "easy", 520,
     "Tortilla 120, Chicken breast 250, Cucumber 100, Tomato 100, Cabbage 100, Sour cream 60, Garlic 5, Vegetable oil 15, Salt 2",
     ["Fry seasoned chicken strips.", "Mix sour cream with garlic.",
      "Fill tortillas with chicken, vegetables and sauce; roll and toast in a dry pan."]),
    ("beef_stroganoff", "Beef stroganoff", "Бефстроганов", 35, 3, "medium", 520,
     "Beef 500, Onion 120, Sour cream 200, Mushrooms 200, Wheat flour 15, Butter 20, Salt 5, Black pepper 1, Buckwheat 200",
     ["Cook buckwheat as a side.", "Cut beef in thin strips and fry quickly in butter.",
      "Add onion and mushrooms, then flour and sour cream; simmer 10 minutes."]),
    ("broccoli_bake", "Broccoli cheese bake", "Запеканка из брокколи с сыром", 35, 3, "easy", 290,
     "Broccoli 500, Eggs 110, Milk 150, Cheese 100, Salt 3",
     ["Blanch broccoli 3 minutes.", "Put in a dish, pour over eggs whisked with milk.",
      "Top with cheese, bake 20 minutes at 190C."]),
    ("baursak", "Baursaks", "Баурсаки", 90, 8, "medium", 310,
     "Wheat flour 500, Milk 250, Eggs 55, Sugar 30, Baking powder 10, Vegetable oil 500, Salt 5",
     ["Make a soft dough from flour, warm milk, egg, sugar, salt and baking powder; rest 1 hour.",
      "Roll 1 cm thick, cut into squares.", "Deep-fry in hot oil until puffed and golden."]),
    ("kuurdak", "Kuyrdak (fried meat and potatoes)", "Куырдак", 50, 4, "medium", 560,
     "Lamb 600, Potato 500, Onion 200, Vegetable oil 40, Black pepper 2, Salt 8",
     ["Fry lamb pieces in a hot pot until browned.", "Add onion, then potato cubes.",
      "Cover and cook on low heat 25 minutes, stirring now and then."]),
    ("fried_eggs", "Fried eggs with tomatoes", "Яичница с помидорами", 10, 2, "easy", 260,
     "Eggs 220, Tomato 200, Butter 15, ?Green onion 10, Salt 2, Black pepper 1",
     ["Melt butter in a pan and fry tomato slices 2 minutes.",
      "Crack the eggs on top, salt and pepper them.",
      "Cover and cook 3-4 minutes until the whites set. Sprinkle green onion."]),
    ("semolina_porridge", "Semolina porridge", "Манная каша", 10, 2, "easy", 280,
     "Milk 500, Semolina 60, Sugar 20, Butter 15, Salt 1",
     ["Bring the milk to a boil with sugar and salt.",
      "Pour in semolina in a thin stream, whisking all the time.",
      "Cook on low heat 3-4 minutes, stirring. Add butter and serve."]),
    ("rice_porridge", "Milk rice porridge", "Рисовая каша на молоке", 30, 3, "easy", 300,
     "Rice 150, Milk 600, Water 200, Sugar 25, Butter 20, ?Raisins 30, Salt 1",
     ["Boil rice in water for 8 minutes until the water is gone.",
      "Add milk, sugar and salt; simmer on low heat 15-20 minutes, stirring.",
      "Stir in butter and raisins, rest 5 minutes."]),
    ("granola_yogurt", "Yogurt with baked oat granola and berries", "Йогурт с гранолой и ягодами", 25, 2, "easy", 360,
     "Oats 100, Honey 30, Vegetable oil 15, Yogurt 300, Berries 150, ?Sunflower seeds 20, Cinnamon 1",
     ["Mix oats, seeds, honey, oil and cinnamon.",
      "Bake on a tray at 170C for 15 minutes, stirring once; cool.",
      "Layer yogurt, berries and granola in bowls."]),
    ("avocado_toast", "Avocado toast with egg", "Тост с авокадо и яйцом", 15, 2, "easy", 390,
     "Bread 120, Avocado 170, Eggs 110, Lemon 15, ?Chili pepper 2, Salt 2, Black pepper 1",
     ["Toast the bread.", "Mash avocado with lemon juice, salt and pepper.",
      "Fry or poach the eggs 3-4 minutes.", "Spread avocado on toast, top with the egg and chili."]),
    ("french_toast", "French toast (sweet grenki)", "Сладкие гренки", 15, 2, "easy", 350,
     "Bread 160, Eggs 110, Milk 100, Sugar 20, Butter 20, Cinnamon 1, ?Honey 20",
     ["Whisk eggs, milk, sugar and cinnamon.", "Dip bread slices on both sides.",
      "Fry in butter 2 minutes per side until golden. Serve with honey."]),
]


# Which meal each classic suits (breakfast / lunch / dinner) and how many days the cooked
# dish keeps in the fridge (used by the batch-cooking planner).
MEAL_TYPES = ["breakfast", "lunch", "dinner"]
_RECIPE_META = """
plov | lunch dinner | 3
lagman | lunch dinner | 2
beshbarmak | lunch dinner | 2
syrniki | breakfast | 2
oladyi | breakfast | 1
borsch | lunch dinner | 4
manty | lunch dinner | 2
omelette | breakfast | 1
shakshuka | breakfast dinner | 1
spinach_scramble | breakfast | 1
pesto_pasta | lunch dinner | 2
spinach_pesto_pasta | lunch dinner | 2
carbonara | lunch dinner | 1
chicken_rice | lunch dinner | 3
chicken_soup | lunch dinner | 3
buckwheat_mushrooms | lunch dinner | 3
fried_potatoes | lunch dinner | 1
mashed_cutlets | lunch dinner | 3
vinegret | lunch dinner | 2
olivier | lunch dinner | 1
summer_salad | lunch dinner | 1
greek_salad | lunch dinner | 1
caesar | lunch dinner | 1
lentil_soup | lunch dinner | 3
pumpkin_soup | lunch dinner | 3
mushroom_soup | lunch dinner | 3
shchi | lunch dinner | 4
salmon_potatoes | lunch dinner | 2
fish_cutlets | lunch dinner | 2
shrimp_pasta | dinner | 1
chicken_stirfry | lunch dinner | 2
fried_rice | lunch dinner | 2
tofu_stirfry | dinner | 2
chickpea_curry | lunch dinner | 3
stuffed_peppers | lunch dinner | 3
zucchini_fritters | breakfast dinner | 2
eggplant_stew | lunch dinner | 3
cabbage_rolls_lazy | lunch dinner | 3
oatmeal | breakfast | 1
banana_pancakes | breakfast | 1
cottage_casserole | breakfast | 3
bliny | breakfast | 2
apple_charlotte | | 3
tuna_sandwich | breakfast lunch | 1
cheese_toast | breakfast | 1
chicken_wrap | lunch dinner | 1
beef_stroganoff | lunch dinner | 2
broccoli_bake | dinner | 2
baursak | breakfast | 3
kuurdak | lunch dinner | 2
fried_eggs | breakfast | 1
semolina_porridge | breakfast | 1
rice_porridge | breakfast | 2
granola_yogurt | breakfast | 1
avocado_toast | breakfast | 1
french_toast | breakfast | 1
"""


def _parse_meta():
    out = {}
    for line in _RECIPE_META.strip().splitlines():
        rid, meals, days = (part.strip() for part in line.split("|"))
        out[rid] = (meals.split(), int(days))
    return out


def _parse_recipes():
    meta = _parse_meta()
    rows = []
    for rid, title, title_ru, minutes, servings, difficulty, kcal, ingredients, steps in _RECIPES:
        needs = []
        for item in ingredients.split(","):
            item = item.strip()
            optional = item.startswith("?")
            name, grams = item.lstrip("?").rsplit(" ", 1)
            needs.append({"name": name.strip(), "amount_g": float(grams), "optional": optional})
        rows.append(
            {
                "rid": f"seed:{rid}",
                "title": title,
                "title_ru": title_ru,
                "cook_time": minutes,
                "servings": servings,
                "difficulty": difficulty,
                "kcal_per_serving": kcal,
                "steps": steps,
                "needs": needs,
                "meals": meta[rid][0],
                "fridge_life_days": meta[rid][1],
            }
        )
    return rows


RECIPES = _parse_recipes()
