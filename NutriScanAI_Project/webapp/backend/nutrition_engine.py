"""NutriScan AI - nutrition lookup + condition-specific verdicts (rule based).

Verdicts:  PROCEED  = fits this condition
           CAUTION  = small portion / occasionally
           BAD      = avoid

All numbers are APPROXIMATE per typical serving and the advice is general
guidance, NOT medical advice. To improve accuracy, add rows from the Indian
Food Composition Tables (IFCT 2017) to  extra_nutrition.csv  (see load_extra_csv).
"""
import csv, difflib, os, re

DISCLAIMER = ("Approximate, general guidance only - not medical advice. "
              "Please follow your doctor’s or dietitian’s plan.")

CONDITIONS = {
    "diabetes": "Diabetes / high blood sugar",
    "hypertension": "High blood pressure",
    "heart": "Heart disease / high cholesterol",
    "weight_loss": "Obesity / weight loss",
    "kidney": "Kidney disease",
    "fatty_liver": "Fatty liver",
    "pcos": "PCOS / PCOD",
    "thyroid": "Thyroid (hypothyroidism)",
    "gout": "Gout / high uric acid",
    "acidity": "Acidity / GERD / gastritis",
    "celiac": "Celiac / gluten intolerance",
    "lactose": "Lactose intolerance",
    "anemia": "Anemia (low iron)",
    "general": "General healthy eating",
}
# (what it is in one line, what the app checks)
CONDITION_INFO = {
    "diabetes": ("Blood sugar rises quickly after sugary or starchy food.", "carbs, sugar, glycemic index, fibre"),
    "hypertension": ("Too much salt keeps blood pressure high.", "sodium, salty processed food"),
    "heart": ("Fat and cholesterol affect heart and arteries.", "total fat, fried, creamy, processed meat"),
    "weight_loss": ("Calories matter when you are losing weight.", "calories, fried, sugar"),
    "kidney": ("Kidneys struggle with salt and excess protein.", "sodium, protein load, processed meat"),
    "fatty_liver": ("Sugar and fried food add fat to the liver.", "sugar, sweet drinks, fried, refined carbs"),
    "pcos": ("Insulin resistance is common, so low-GI food helps.", "glycemic index, sugar, refined carbs, fibre"),
    "thyroid": ("Slow metabolism makes weight gain easier.", "sugar, fried, calories (and medicine timing)"),
    "gout": ("High uric acid is triggered by purines and sugary drinks.", "red meat, seafood, organ meat, fructose"),
    "acidity": ("Spicy, oily food can trigger reflux and gastritis.", "spicy, fried, creamy, caffeine"),
    "celiac": ("Gluten (wheat, barley, rye) damages the gut.", "gluten-containing breads, batters, semolina"),
    "lactose": ("Milk sugar causes bloating and cramps.", "milk-based sweets, ice cream, cream, paneer"),
    "anemia": ("Low iron needs iron-rich food and good absorption.", "iron-rich foods, tea/coffee with meals"),
    "general": ("A balanced, everyday-healthy choice.", "sugar, fried, salt, calories"),
}
VERDICT = {"good": "PROCEED", "limit": "CAUTION", "avoid": "BAD"}
LEVEL_ORDER = {"good": 0, "limit": 1, "avoid": 2}


def _d(kcal, p, c, f, na, fib, sug, gi, tags=""):
    return dict(kcal=kcal, protein=p, carbs=c, fat=f, sodium=na, fiber=fib,
                sugar=sug, gi=gi, tags=set(tags.split()))

# kcal, protein g, carbs g, fat g, sodium mg, fiber g, sugar g, GI band, tags
NUTRITION = {
    # ---------- Indian mains / curries ----------
    "biryani": _d(490, 23, 60, 16, 800, 2, 3, "high", "refined_carb high_sodium"),
    "veg biryani": _d(420, 9, 66, 13, 700, 4, 4, "high", "refined_carb veg"),
    "butter chicken": _d(438, 30, 14, 28, 720, 2, 6, "low", "creamy"),
    "chicken curry": _d(243, 22, 7, 14, 520, 2, 3, "low", ""),
    "chicken tikka masala": _d(380, 28, 12, 24, 700, 2, 6, "low", "creamy"),
    "dal makhani": _d(310, 12, 30, 16, 500, 7, 3, "low", "creamy veg high_fiber"),
    "dal": _d(180, 9, 26, 5, 400, 6, 2, "low", "veg high_fiber"),
    "dal tadka": _d(190, 9, 26, 6, 420, 6, 2, "low", "veg high_fiber"),
    "paneer butter masala": _d(400, 15, 15, 32, 650, 3, 8, "low", "creamy veg"),
    "palak paneer": _d(280, 14, 10, 21, 500, 4, 3, "low", "veg"),
    "kadai paneer": _d(320, 16, 12, 24, 600, 3, 5, "low", "veg"),
    "chole": _d(240, 10, 35, 7, 480, 9, 5, "low", "veg high_fiber"),
    "rajma": _d(220, 9, 36, 4, 420, 9, 3, "low", "veg high_fiber"),
    "khichdi": _d(240, 9, 40, 5, 420, 5, 2, "med", "veg high_fiber"),
    "aloo gobi": _d(160, 4, 18, 8, 350, 4, 3, "med", "veg"),
    "aloo matar": _d(180, 5, 24, 8, 380, 5, 4, "med", "veg"),
    "dum aloo": _d(250, 4, 28, 14, 450, 4, 3, "med", "veg"),
    "bhindi masala": _d(140, 3, 13, 9, 300, 4, 3, "low", "veg"),
    "baingan bharta": _d(150, 3, 14, 9, 320, 5, 5, "low", "veg"),
    "karela": _d(110, 3, 9, 7, 250, 4, 2, "low", "veg high_fiber"),
    "kadhi pakoda": _d(290, 8, 28, 16, 560, 3, 4, "med", "fried veg"),
    "kofta": _d(380, 10, 22, 28, 600, 3, 4, "med", "fried creamy"),
    "navratan korma": _d(340, 8, 24, 24, 520, 4, 9, "med", "creamy veg"),
    "maach jhol": _d(220, 22, 6, 12, 480, 1, 2, "low", "fish"),
    "fish curry": _d(230, 22, 6, 13, 500, 1, 2, "low", "fish"),
    "egg curry": _d(250, 14, 8, 18, 520, 1, 3, "low", ""),
    "egg bhurji": _d(210, 13, 5, 15, 380, 1, 2, "low", ""),
    "mutton curry": _d(330, 26, 6, 22, 560, 1, 3, "low", ""),
    "sarson da saag": _d(220, 8, 14, 15, 380, 6, 3, "low", "veg high_fiber"),
    # ---------- breads / rice ----------
    "naan": _d(260, 9, 45, 5, 420, 2, 3, "high", "refined_carb"),
    "roti": _d(120, 3.5, 20, 3, 150, 3, 0.5, "med", "veg"),
    "chapati": _d(120, 3.5, 20, 3, 150, 3, 0.5, "med", "veg"),
    "misi roti": _d(140, 5, 21, 4, 170, 4, 1, "med", "veg high_fiber"),
    "makki di roti": _d(170, 4, 30, 4, 140, 4, 1, "med", "veg"),
    "paratha": _d(260, 5, 34, 12, 330, 3, 1, "med", "refined_carb veg"),
    "aloo paratha": _d(300, 6, 40, 13, 380, 3, 2, "high", "refined_carb veg"),
    "puri": _d(250, 4, 28, 14, 190, 2, 1, "high", "fried refined_carb"),
    "bhatura": _d(300, 7, 40, 13, 380, 2, 2, "high", "fried refined_carb"),
    "chole bhature": _d(600, 17, 75, 26, 900, 8, 6, "high", "fried refined_carb high_sodium veg"),
    "steamed rice": _d(205, 4, 45, 0.4, 2, 0.6, 0, "high", "refined_carb"),
    "jeera rice": _d(250, 5, 46, 5, 300, 1, 0, "high", "refined_carb"),
    "pulao": _d(300, 6, 50, 8, 450, 2, 2, "high", "refined_carb"),
    "curd rice": _d(230, 6, 38, 5, 300, 1, 3, "med", "veg"),
    "lemon rice": _d(280, 5, 48, 7, 400, 2, 1, "high", "refined_carb veg"),
    # ---------- South Indian / breakfast ----------
    "dosa": _d(168, 4, 29, 4, 200, 1, 0.5, "high", "veg"),
    "masala dosa": _d(250, 6, 38, 8, 380, 3, 2, "high", "veg"),
    "idli": _d(140, 4, 30, 0.5, 200, 1.5, 0.5, "med", "veg grilled_or_steamed"),
    "vada": _d(200, 6, 22, 10, 300, 3, 1, "med", "fried veg"),
    "medu vada": _d(200, 6, 22, 10, 300, 3, 1, "med", "fried veg"),
    "uttapam": _d(210, 6, 34, 5, 330, 3, 2, "med", "veg"),
    "sambar": _d(110, 5, 16, 3, 520, 4, 3, "low", "veg high_fiber"),
    "upma": _d(250, 6, 38, 8, 430, 3, 2, "med", "veg"),
    "poha": _d(270, 5, 45, 8, 400, 2, 2, "med", "veg"),
    "dhokla": _d(160, 6, 24, 4, 430, 2, 4, "med", "veg grilled_or_steamed"),
    "thepla": _d(150, 4, 20, 6, 250, 3, 1, "med", "veg"),
    "kuzhi paniyaram": _d(190, 5, 28, 6, 280, 2, 1, "med", "veg"),
    "appam": _d(130, 2, 25, 2, 90, 1, 3, "high", "veg"),
    # ---------- street food / snacks / chaat ----------
    "samosa": _d(262, 4, 24, 17, 423, 2, 1, "med", "fried refined_carb veg"),
    "kachori": _d(240, 5, 26, 13, 300, 2, 1, "med", "fried"),
    "pakora": _d(230, 5, 20, 14, 330, 3, 1, "med", "fried veg"),
    "onion bhaji": _d(230, 5, 20, 14, 330, 3, 2, "med", "fried veg"),
    "pani puri": _d(200, 3, 30, 8, 400, 2, 4, "high", "fried"),
    "golgappa": _d(200, 3, 30, 8, 400, 2, 4, "high", "fried"),
    "sev puri": _d(250, 5, 30, 12, 480, 3, 4, "high", "fried"),
    "bhel puri": _d(220, 5, 36, 6, 420, 3, 5, "high", "refined_carb"),
    "dahi puri": _d(240, 6, 32, 10, 450, 2, 6, "high", "fried"),
    "aloo tikki": _d(220, 4, 28, 10, 380, 3, 2, "high", "fried veg"),
    "ragda pattice": _d(330, 10, 45, 12, 650, 7, 4, "high", "fried veg"),
    "pav bhaji": _d(400, 10, 60, 14, 900, 6, 7, "high", "refined_carb high_sodium veg"),
    "vada pav": _d(290, 6, 40, 12, 560, 3, 3, "high", "fried refined_carb veg"),
    "misal pav": _d(420, 14, 55, 16, 850, 8, 5, "high", "refined_carb high_sodium veg"),
    "dabeli": _d(300, 6, 44, 11, 520, 3, 8, "high", "refined_carb veg"),
    "kathi roll": _d(380, 14, 42, 17, 700, 3, 3, "med", "refined_carb"),
    "momos": _d(210, 8, 28, 7, 480, 2, 2, "med", "grilled_or_steamed"),
    "fried momos": _d(320, 8, 30, 18, 520, 2, 2, "med", "fried"),
    "frankie": _d(380, 14, 42, 17, 700, 3, 3, "med", "refined_carb"),
    "chicken 65": _d(330, 25, 10, 21, 680, 1, 1, "low", "fried high_sodium"),
    "corn chaat": _d(150, 5, 28, 3, 300, 4, 5, "med", "veg"),
    "sprouts chaat": _d(130, 8, 20, 2, 280, 6, 3, "low", "veg high_fiber"),
    "papdi chaat": _d(290, 6, 38, 13, 520, 3, 5, "high", "fried"),
    "jhal muri": _d(180, 4, 32, 4, 380, 3, 2, "high", "refined_carb"),
    # ---------- tandoor / grill ----------
    "tandoori chicken": _d(260, 28, 3, 14, 600, 0.5, 1, "low", "grilled_or_steamed"),
    "chicken tikka": _d(200, 25, 5, 9, 450, 0.5, 1, "low", "grilled_or_steamed"),
    "paneer tikka": _d(260, 15, 8, 18, 500, 1, 3, "low", "grilled_or_steamed veg"),
    "seekh kebab": _d(250, 18, 6, 17, 520, 1, 1, "low", "grilled_or_steamed"),
    "raita": _d(90, 4, 8, 4, 200, 0.5, 5, "low", "veg"),
    # ---------- sweets / drinks ----------
    "gulab jamun": _d(300, 4, 45, 13, 40, 0.5, 35, "high", "sweet fried"),
    "jalebi": _d(300, 2, 60, 7, 10, 0.5, 40, "high", "sweet fried refined_carb"),
    "rasgulla": _d(190, 4, 40, 2, 25, 0, 35, "high", "sweet"),
    "rasmalai": _d(260, 8, 32, 11, 90, 0, 28, "high", "sweet creamy"),
    "kheer": _d(250, 6, 38, 8, 70, 0.5, 28, "high", "sweet creamy"),
    "gajar ka halwa": _d(320, 5, 42, 15, 60, 3, 32, "high", "sweet"),
    "laddu": _d(190, 3, 26, 9, 20, 1, 20, "high", "sweet"),
    "barfi": _d(180, 4, 24, 8, 30, 0.5, 20, "high", "sweet"),
    "kulfi": _d(190, 5, 24, 8, 60, 0, 22, "med", "sweet creamy"),
    "lassi": _d(220, 7, 36, 5, 100, 0, 32, "med", "sweet creamy"),
    "salted lassi": _d(110, 6, 10, 5, 400, 0, 8, "low", "veg"),
    "masala chai": _d(110, 3, 16, 4, 60, 0, 14, "med", "sweet"),
    "sugarcane juice": _d(180, 0, 45, 0, 20, 0, 40, "high", "sweet"),
    # ---------- Food-101 style ----------
    "pizza": _d(285, 12, 36, 10, 640, 2, 4, "med", "fast_food refined_carb high_sodium"),
    "hamburger": _d(354, 17, 29, 17, 497, 1, 6, "med", "fast_food refined_carb"),
    "french fries": _d(312, 3.4, 41, 15, 210, 4, 0.5, "high", "fried fast_food refined_carb"),
    "hot dog": _d(290, 10, 23, 17, 670, 1, 4, "med", "processed_meat fast_food high_sodium"),
    "sushi": _d(200, 9, 38, 1, 400, 1, 4, "high", "fish refined_carb"),
    "sashimi": _d(130, 26, 0, 3, 60, 0, 0, "low", "fish"),
    "ice cream": _d(207, 3.5, 24, 11, 80, 0.5, 21, "med", "sweet creamy"),
    "caesar salad": _d(190, 7, 8, 15, 520, 2, 2, "low", "creamy high_sodium"),
    "greek salad": _d(160, 4, 8, 13, 500, 2, 5, "low", "veg"),
    "apple pie": _d(296, 2, 43, 14, 240, 2, 20, "high", "sweet refined_carb"),
    "chocolate cake": _d(370, 5, 50, 18, 300, 2, 35, "high", "sweet"),
    "cheesecake": _d(320, 6, 26, 23, 260, 0.5, 20, "med", "sweet creamy"),
    "donuts": _d(260, 3, 31, 14, 260, 1, 14, "high", "sweet fried refined_carb"),
    "pancakes": _d(227, 6, 28, 10, 430, 1, 6, "high", "sweet refined_carb"),
    "waffles": _d(291, 8, 33, 14, 511, 1, 6, "high", "sweet refined_carb"),
    "fried rice": _d(238, 6, 41, 5, 530, 1, 1, "high", "refined_carb high_sodium"),
    "spaghetti bolognese": _d(330, 18, 40, 10, 520, 3, 6, "med", "refined_carb"),
    "spaghetti carbonara": _d(420, 16, 45, 19, 600, 2, 2, "med", "creamy refined_carb processed_meat"),
    "lasagna": _d(336, 18, 31, 15, 620, 3, 6, "med", "creamy high_sodium"),
    "chicken wings": _d(320, 27, 0, 22, 550, 0, 0, "low", "fried"),
    "fried chicken": _d(320, 26, 11, 19, 610, 0.5, 0, "low", "fried high_sodium"),
    "grilled salmon": _d(230, 25, 0, 14, 70, 0, 0, "low", "fish grilled_or_steamed"),
    "steak": _d(270, 26, 0, 18, 60, 0, 0, "low", ""),
    "omelette": _d(154, 11, 0.6, 12, 310, 0, 0.5, "low", ""),
    "guacamole": _d(150, 2, 8, 13, 250, 6, 1, "low", "veg"),
    "hummus": _d(170, 8, 14, 10, 380, 5, 1, "low", "veg high_fiber"),
    "falafel": _d(333, 13, 32, 18, 294, 5, 2, "med", "fried veg"),
    "miso soup": _d(40, 3, 5, 1, 630, 1, 1, "low", "high_sodium"),
    "ramen": _d(436, 15, 60, 15, 1800, 3, 3, "high", "high_sodium refined_carb"),
    "pad thai": _d(400, 14, 55, 14, 900, 3, 10, "high", "high_sodium refined_carb"),
    "dumplings": _d(240, 10, 30, 9, 500, 2, 2, "med", ""),
    "nachos": _d(346, 9, 36, 19, 816, 4, 2, "med", "fried high_sodium fast_food"),
    "tacos": _d(226, 9, 21, 11, 420, 3, 2, "med", ""),
    "club sandwich": _d(500, 28, 40, 24, 1200, 3, 5, "med", "processed_meat high_sodium"),
}

# generic numbers when a dish is not in the table but its type is recognised
CATEGORY_DEFAULTS = {
    "sweet":  _d(280, 4, 42, 11, 60, 0.5, 30, "high", ""),
    "fried":  _d(260, 5, 26, 15, 350, 2, 2, "med", ""),
    "fish":   _d(220, 22, 3, 12, 300, 0, 0, "low", ""),
    "veg":    _d(180, 6, 18, 9, 420, 4, 4, "low", ""),
    "refined_carb": _d(280, 7, 50, 5, 380, 2, 2, "high", ""),
    "creamy": _d(360, 12, 16, 26, 600, 2, 6, "low", ""),
    "grilled_or_steamed": _d(210, 18, 12, 9, 420, 1, 2, "low", ""),
    "processed_meat": _d(300, 12, 10, 22, 750, 0, 2, "low", ""),
}
CATEGORY_PRIORITY = ["sweet", "fried", "creamy", "processed_meat", "fish",
                     "grilled_or_steamed", "refined_carb", "veg"]

KEYWORD_TAGS = [
    (["cake", "pudding", "tiramisu", "macaron", "cupcake", "churros", "halwa", "laddu", "ladoo",
      "barfi", "burfi", "pastry", "cookie", "brownie", "brulee", "panna cotta", "jamun", "jalebi",
      "kheer", "payasam", "rasmalai", "peda", "pedha", "sandesh", "baklava", "cannoli", "sweet",
      "gulab", "rasgulla", "ice cream", "donut", "pie", "mithai", "malapua", "modak", "mysore pak",
      "ghevar", "imarti", "chikki", "shrikhand", "basundi", "kalakand", "cham cham", "doodhpak",
      "sheera", "sohan", "pootharekulu", "unni appam", "adhirasam", "anarsa", "ariselu", "poornalu",
      "gavvalu", "kajjikaya", "khaja", "qubani", "double ka meetha", "misti doi", "ledikeni",
      "boondi", "pithe", "rabri", "phirni", "sheer korma", "chhena", "bandar", "feni", "kulfi",
      "falooda", "lassi", "jaggery", "sugar"], "sweet"),
    (["fried", "fries", "tempura", "pakora", "pakoda", "bhaji", "vada", "samosa", "kachori", "nuggets",
      "wings", "croquette", "fritter", "puri", "bhature", "bhatura", "tikki", "kofta", "chaat"], "fried"),
    (["salad", "sprouts", "sabzi", "aloo", "gobi", "bhindi", "paneer", "palak", "baingan", "dal", "daal",
      "karela", "matar", "methi", "saag", "sambar", "rasam", "kadhi", "chana", "chole", "rajma"], "veg"),
    (["fish", "salmon", "tuna", "sashimi", "sushi", "prawn", "shrimp", "maach", "jhol"], "fish"),
    (["grilled", "tandoori", "tikka", "kebab", "kabab", "steamed", "idli", "dhokla", "momo"], "grilled_or_steamed"),
    (["biryani", "pulao", "rice", "pasta", "noodle", "bread", "naan", "paratha", "pizza", "burger",
      "roti", "chapati", "thepla", "dosa", "uttapam", "poha", "upma"], "refined_carb"),
    (["butter", "creamy", "malai", "korma", "alfredo", "carbonara", "cream", "makhani"], "creamy"),
    (["bacon", "ham", "sausage", "hot dog", "salami", "pepperoni"], "processed_meat"),
    (["pickle", "achar", "ramen", "soup"], "high_sodium"),
]

ALIASES = {
    "chicken biryani": "biryani", "mutton biryani": "biryani", "hyderabadi biryani": "biryani",
    "fish biryani": "biryani", "daal": "dal", "dal fry": "dal", "plain dosa": "dosa",
    "phulka": "roti", "paneer tikka masala": "paneer butter masala", "butter masala": "paneer butter masala",
    "sambar vada": "vada", "tandoori": "tandoori chicken", "chana masala": "chole", "chhole": "chole",
    "rajma chawal": "rajma", "puchka": "pani puri", "dahi": "raita", "curd": "raita",
    "makki di roti sarson da saag": "sarson da saag", "chicken razala": "butter chicken",
    "chicken curry masala": "chicken curry", "daal makhani": "dal makhani", "daal tadka": "dal tadka",
    "daal puri": "puri", "aloo tikki chaat": "aloo tikki", "vada paav": "vada pav", "pav bhaji masala": "pav bhaji",
    "chicken fried rice": "fried rice", "white rice": "steamed rice", "rice": "steamed rice",
    "tea": "masala chai", "chai": "masala chai", "momo": "momos", "pakoda": "pakora", "bhajia": "pakora",
    "aloo shimla mirch": "aloo gobi", "aloo methi": "aloo gobi", "karela bharta": "karela",
    "gajar halwa": "gajar ka halwa", "ladoo": "laddu", "burfi": "barfi", "ras malai": "rasmalai",
    "bread pakora": "pakora", "egg roll": "kathi roll", "chicken roll": "kathi roll",
}


def load_extra_csv(path):
    """Add/override dishes from a CSV with columns:
    name,kcal,protein,carbs,fat,sodium,fiber,sugar,gi,tags   (gi: low/med/high, tags space separated)"""
    if not os.path.exists(path):
        return 0
    n = 0
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            try:
                NUTRITION[_norm(r["name"])] = _d(
                    float(r["kcal"]), float(r["protein"]), float(r["carbs"]), float(r["fat"]),
                    float(r["sodium"]), float(r.get("fiber") or 0), float(r.get("sugar") or 0),
                    (r.get("gi") or "med").strip(), r.get("tags") or "")
                n += 1
            except (KeyError, ValueError):
                continue
    return n


def _norm(name):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", name.lower())).strip()


def _copy(d):
    return dict(d, tags=set(d["tags"]))


def _lookup_base(food_name):
    """Return (matched_key, info, how) where how = exact | fuzzy | category | unknown."""
    key = _norm(food_name)
    key = ALIASES.get(key, key)
    if key in NUTRITION:
        return key, _copy(NUTRITION[key]), "exact"
    close = difflib.get_close_matches(key, NUTRITION.keys(), n=1, cutoff=0.86)
    if close:
        return close[0], _copy(NUTRITION[close[0]]), "fuzzy"
    padded = f" {key} "
    tags = {t for words, t in KEYWORD_TAGS for w in words if w in padded}
    for cat in CATEGORY_PRIORITY:
        if cat in tags:
            info = _copy(CATEGORY_DEFAULTS[cat]); info["tags"] = tags
            return None, info, "category"
    empty = dict(kcal=None, protein=None, carbs=None, fat=None, sodium=None,
                 fiber=None, sugar=None, gi=None, tags=tags)
    return None, empty, "unknown"


_W = lambda words: re.compile(r"\b(?:" + "|".join(re.escape(w) for w in words) + ")")
_GLUTEN = _W(["naan", "kulcha", "roti", "chapati", "phulka", "paratha", "puri", "poori", "bhatura", "bhature", "bread", "pav",
              "pizza", "pasta", "spaghetti", "lasagna", "burger", "sandwich", "noodle", "ramen", "dumpling", "momo", "roll",
              "frankie", "samosa", "kachori", "pancake", "waffle", "donut", "cake", "pie", "upma", "thepla", "baati", "churma",
              "sheera", "ghevar", "jalebi", "malapua", "hot dog", "pad thai", "tacos"])
_GLUTEN_FREE = _W(["makki", "rice noodle"])
_GLUTEN_MAYBE = _W(["gulab jamun", "cheesecake", "soup", "sauce", "manchurian", "pakora", "bhaji", "bhel", "chaat", "falafel", "nachos", "fried"])
_DAIRY_HIGH = _W(["kheer", "rasmalai", "ras malai", "kulfi", "ice cream", "lassi", "basundi", "rabri", "phirni", "milk", "kalakand",
                  "peda", "pedha", "barfi", "burfi", "gulab jamun", "doodhpak", "shrikhand", "doi", "rasgulla", "sandesh", "cham cham",
                  "chhena", "malai", "falooda", "payasam", "custard", "pudding", "mousse", "brulee", "tiramisu", "panna cotta",
                  "carbonara", "alfredo", "lasagna", "cheesecake", "ledikeni", "double ka meetha", "sheer korma"])
_DAIRY_LOW = _W(["paneer", "curd", "raita", "butter", "cheese", "pizza", "ghee", "dahi", "makhani", "korma"])
_PURINE_HIGH = _W(["mutton", "lamb", "beef", "steak", "ribs", "liver", "organ", "sardine", "mackerel", "anchovy", "prawn", "shrimp",
                   "crab", "lobster", "scallop", "oyster", "mussel", "clam", "tuna", "kebab", "kabab", "bacon", "sausage", "hot dog",
                   "carpaccio", "tartare", "seekh"])
_PURINE_MOD = _W(["chicken", "fish", "salmon", "maach", "sushi", "sashimi", "wings"])
_SPICY = _W(["masala", "curry", "vindaloo", "kadai", "tikka", "chaat", "pani puri", "golgappa", "pav bhaji", "misal", "chicken 65",
             "biryani", "achar", "pickle", "schezwan", "chilli", "chili", "rasam", "kebab", "ragda", "jhol", "tandoori"])
_CAFFEINE = _W(["chai", "tea", "coffee", "cola"])
_SUGAR_DRINK = _W(["sugarcane", "juice", "soda", "cola", "lassi", "milkshake", "falooda"])
_IRON = _W(["palak", "saag", "spinach", "methi", "dal", "daal", "rajma", "chole", "chana", "lentil", "liver", "mutton", "beef",
            "steak", "egg", "sprouts", "beet", "ragi", "jaggery", "dates", "poha", "khichdi", "hummus", "falafel", "sambar", "karela"])


def _derive(text, tags):
    """Extra tags worked out from the dish name (gluten, dairy, purine, spicy, iron, ...)."""
    t = set(tags)
    if _GLUTEN.search(text) and not _GLUTEN_FREE.search(text): t.add("gluten")
    elif _GLUTEN_MAYBE.search(text) or "fried" in t: t.add("gluten_maybe")
    if _DAIRY_HIGH.search(text): t.add("dairy_high")
    elif _DAIRY_LOW.search(text) or "creamy" in t: t.add("dairy_low")
    if _PURINE_HIGH.search(text): t.add("purine_high")
    elif _PURINE_MOD.search(text) or "fish" in t: t.add("purine_mod")
    if _SPICY.search(text) and not re.search(r"\b(chai|tea)\b", text): t.add("spicy")
    if _CAFFEINE.search(text): t.add("caffeine")
    if _SUGAR_DRINK.search(text): t.add("sugary_drink")
    if _IRON.search(text): t.add("iron")
    return t


def lookup(food_name):
    key, info, how = _lookup_base(food_name)
    info["tags"] = _derive(_norm(food_name) + " " + (key or ""), info["tags"])
    return key, info, how


def _scale(info, s):
    if s == 1 or info["kcal"] is None:
        return info
    out = dict(info)
    for k in ("kcal", "protein", "carbs", "fat", "sodium", "fiber", "sugar"):
        out[k] = round(info[k] * s, 1)
    return out


def _worse(a, b):
    return a if LEVEL_ORDER[a] >= LEVEL_ORDER[b] else b


def _ge(v, x):
    return v is not None and v >= x


# ------------------------------------------------------------------ rules
def _sweet(i, t):
    """'avoid' for clearly sugary items (15 g+), 'limit' for mildly sweet ones (e.g. a cup of sweet chai)."""
    if _ge(i["sugar"], 15) or ("sweet" in t and i["sugar"] is None):
        return "avoid"
    return "limit" if "sweet" in t else None


def _rule_diabetes(i, t):
    lvl, why = "good", []
    if _sweet(i, t):
        lvl = _sweet(i, t); why.append("Sugar-rich: likely to spike blood glucose quickly")
    if _ge(i["carbs"], 80):
        lvl = "avoid"; why.append("Very high total carbohydrate for one serving")
    elif _ge(i["carbs"], 60) or ("refined_carb" in t and _ge(i["carbs"], 40)):
        lvl = _worse(lvl, "limit"); why.append("High in refined/total carbohydrate")
    if i["gi"] == "high" and _ge(i["carbs"], 30):
        lvl = _worse(lvl, "limit"); why.append("High glycemic index: raises sugar fast")
    if "fried" in t:
        lvl = _worse(lvl, "limit"); why.append("Fried: extra fat and calories worsen insulin resistance")
    if lvl == "good" and (_ge(i["fiber"], 5) or i["gi"] == "low"):
        why.append("Low glycemic impact and/or fibre-rich: good for blood sugar")
    tips = {"good": ["Pair with vegetables or protein; keep portion moderate."],
            "limit": ["Take a half portion, add vegetables/protein, prefer whole grains or millets, "
                      "and walk 10-15 min after eating."],
            "avoid": ["Skip it or keep for a rare occasion; choose fruit, nuts, roasted chana or "
                      "unsweetened curd instead."]}[lvl]
    return lvl, why, tips


def _rule_hypertension(i, t):
    lvl, why = "good", []
    if _ge(i["sodium"], 1000):
        lvl = "avoid"; why.append("Very high sodium (>1000 mg per serving)")
    elif _ge(i["sodium"], 700) or "high_sodium" in t:
        lvl = "limit"; why.append("High sodium")
    if "processed_meat" in t:
        lvl = _worse(lvl, "limit"); why.append("Processed meat is usually salt-heavy")
    if "fried" in t and lvl == "good":
        lvl = "limit"; why.append("Fried snacks are usually heavily salted")
    tips = {"good": ["Still go easy on added salt, pickles and papad."],
            "limit": ["Ask for less salt, skip chutney/pickle/extra sauce, add a potassium-rich side "
                      "(banana, vegetables)."],
            "avoid": ["Choose a home-cooked low-salt alternative and drink water through the day."]}[lvl]
    return lvl, why, tips


def _rule_heart(i, t):
    lvl, why = "good", []
    if _ge(i["fat"], 25):
        lvl = "avoid"; why.append("Very high fat per serving")
    elif _ge(i["fat"], 18):
        lvl = "limit"; why.append("High fat")
    if "fried" in t:
        lvl = _worse(lvl, "limit"); why.append("Fried: trans/saturated fat risk")
    if "creamy" in t:
        lvl = _worse(lvl, "limit"); why.append("Cream/butter/ghee-based: saturated fat")
    if "processed_meat" in t:
        lvl = _worse(lvl, "limit"); why.append("Processed meat is linked to higher heart risk")
    if lvl == "good" and ({"fish", "grilled_or_steamed", "high_fiber"} & t):
        why.append("Grilled/steamed, fish or fibre-rich choices are heart-friendly")
    tips = {"good": ["Heart-friendly choice; keep portions sensible."],
            "limit": ["Prefer grilled/steamed/baked versions and use less oil, ghee, butter or cream."],
            "avoid": ["Swap for fish, dal, vegetables or grilled options."]}[lvl]
    return lvl, why, tips


def _rule_weight(i, t):
    lvl, why = "good", []
    if _ge(i["kcal"], 500):
        lvl = "avoid"; why.append("Very energy-dense (500+ kcal per serving)")
    elif _ge(i["kcal"], 350):
        lvl = "limit"; why.append("Fairly high in calories")
    if "fried" in t:
        lvl = _worse(lvl, "limit"); why.append("Fried: lots of extra calories from oil")
    if "sweet" in t:
        lvl = _worse(lvl, "limit"); why.append("Added sugar: calories without fullness")
    if lvl == "good" and _ge(i["protein"], 20):
        why.append("Good protein content helps fullness")
    tips = {"good": ["A reasonable choice; add vegetables for volume."],
            "limit": ["Take a half portion or share it; add a salad."],
            "avoid": ["Have a small portion rarely and balance the rest of the day’s meals."]}[lvl]
    return lvl, why, tips


def _rule_kidney(i, t):
    lvl, why = "good", []
    if _ge(i["sodium"], 700) or "high_sodium" in t:
        lvl = "limit"; why.append("High sodium")
    if _ge(i["protein"], 30):
        lvl = _worse(lvl, "limit"); why.append("High protein load")
    if "processed_meat" in t:
        lvl = _worse(lvl, "limit"); why.append("Processed meat: sodium and phosphate additives")
    tips = ["Potassium, phosphorus and protein limits are individual in kidney disease - "
            "confirm with your nephrologist or renal dietitian."]
    return lvl, why, tips


def _rule_general(i, t):
    lvl, why = "good", []
    if "sweet" in t or _ge(i["sugar"], 20):
        lvl = "limit"; why.append("High in added sugar")
    if "fried" in t:
        lvl = _worse(lvl, "limit"); why.append("Deep-fried")
    if _ge(i["sodium"], 900):
        lvl = _worse(lvl, "limit"); why.append("High sodium")
    if _ge(i["kcal"], 550):
        lvl = _worse(lvl, "limit"); why.append("Very energy-dense")
    if lvl == "good" and (_ge(i["fiber"], 5) or {"fish", "grilled_or_steamed"} & t):
        why.append("Fibre-rich, grilled/steamed or fish: a good everyday choice")
    tips = {"good": ["Balanced choice; enjoy in a sensible portion."],
            "limit": ["Enjoy occasionally and in a smaller portion."],
            "avoid": ["Keep for rare occasions."]}[lvl]
    return lvl, why, tips


def _rule_pcos(i, t):
    lvl, why = "good", []
    if _sweet(i, t):
        lvl = _sweet(i, t); why.append("Sugar spikes insulin, which worsens PCOS symptoms")
    if i["gi"] == "high" and _ge(i["carbs"], 30):
        lvl = _worse(lvl, "limit"); why.append("High glycemic index")
    if "refined_carb" in t and _ge(i["carbs"], 40):
        lvl = _worse(lvl, "limit"); why.append("Refined carbohydrate")
    if "fried" in t:
        lvl = _worse(lvl, "limit"); why.append("Fried food adds inflammatory fat")
    if lvl == "good" and (_ge(i["fiber"], 5) or i["gi"] == "low" or _ge(i["protein"], 15)):
        why.append("Low-GI, high-fibre or high-protein: supports insulin balance")
    tips = {"good": ["Pair with protein and vegetables; keep portions moderate."],
            "limit": ["Half portion with salad/protein; prefer millets or whole grains."],
            "avoid": ["Skip it; choose nuts, fruit or unsweetened curd instead."]}[lvl]
    return lvl, why, tips


def _rule_thyroid(i, t):
    lvl, why = "good", []
    if "sweet" in t or _ge(i["sugar"], 20):
        lvl = "limit"; why.append("High sugar: weight gain is easier with a slow metabolism")
    if "fried" in t:
        lvl = _worse(lvl, "limit"); why.append("Fried and calorie-dense")
    if _ge(i["kcal"], 500):
        lvl = _worse(lvl, "limit"); why.append("Very energy-dense")
    if lvl == "good":
        why.append("No major concern for thyroid health")
    tips = ["Take thyroid medicine on an empty stomach and keep a gap of 3-4 hours from soy, "
            "iron/calcium and very high-fibre meals; follow your doctor’s advice."]
    return lvl, why, tips


def _rule_fatty_liver(i, t):
    lvl, why = "good", []
    if _sweet(i, t) or "sugary_drink" in t:
        lvl = "avoid" if (_sweet(i, t) == "avoid" or "sugary_drink" in t) else "limit"; why.append("Sugar/fructose is converted to liver fat")
    if "fried" in t:
        lvl = _worse(lvl, "limit"); why.append("Fried: unhealthy fat")
    if "refined_carb" in t and _ge(i["carbs"], 50):
        lvl = _worse(lvl, "limit"); why.append("Refined carbohydrate load")
    if "processed_meat" in t or _ge(i["fat"], 25):
        lvl = _worse(lvl, "limit"); why.append("High or processed fat")
    if lvl == "good" and (_ge(i["fiber"], 5) or {"fish", "veg"} & t):
        why.append("Fibre, vegetables or fish are liver-friendly")
    tips = {"good": ["Good choice; keep portions sensible and avoid alcohol."],
            "limit": ["Smaller portion, baked/steamed instead of fried, add vegetables."],
            "avoid": ["Avoid sweets and sweet drinks; choose fruit in small amounts."]}[lvl]
    return lvl, why, tips


def _rule_gout(i, t):
    lvl, why = "good", []
    if "purine_high" in t:
        lvl = "avoid"; why.append("High in purines: raises uric acid and can trigger a gout attack")
    elif "purine_mod" in t:
        lvl = "limit"; why.append("Moderate purines: keep portions small")
    if "sugary_drink" in t or "sweet" in t:
        lvl = _worse(lvl, "limit"); why.append("Sugar/fructose raises uric acid")
    if "processed_meat" in t:
        lvl = _worse(lvl, "limit"); why.append("Processed meat")
    if lvl == "good":
        why.append("Low-purine choice")
    tips = ["Drink plenty of water; low-fat dairy and vegetables are generally fine. Avoid alcohol, especially beer."]
    return lvl, why, tips


def _rule_acidity(i, t):
    triggers = [n for n, c in (("spicy", "spicy" in t), ("fried", "fried" in t), ("creamy/very fatty", "creamy" in t or _ge(i["fat"], 25)),
                               ("fast food", "fast_food" in t), ("caffeine", "caffeine" in t)) if c]
    lvl = "good" if not triggers else ("limit" if len(triggers) == 1 else "avoid")
    why = [f"Common reflux trigger: {x}" for x in triggers] or ["Mild food: unlikely to trigger acidity"]
    tips = ["Eat small portions, avoid lying down for 2-3 hours after meals, and avoid very hot, spicy or oily food."]
    return lvl, why, tips


def _rule_celiac(i, t):
    if "gluten" in t:
        return "avoid", ["Contains gluten (wheat/semolina/maida)"], ["Even small amounts harm celiac disease - choose rice, millet, dal or vegetable dishes."]
    if "gluten_maybe" in t:
        return "limit", ["May contain gluten from batter, sauces or shared frying oil"], ["Ask how it is made; choose clearly gluten-free versions."]
    return "good", ["No gluten expected"], ["Still check labels and cross-contamination."]


def _rule_lactose(i, t):
    if "dairy_high" in t:
        return "avoid", ["High in milk sugar (lactose)"], ["Try lactose-free milk or non-dairy versions."]
    if "dairy_low" in t:
        return "limit", ["Contains some dairy (paneer, curd, butter or cream)"], ["Curd, paneer and ghee are often tolerated in small amounts."]
    return "good", ["No significant dairy"], ["Fine for lactose intolerance."]


def _rule_anemia(i, t):
    lvl, why = "good", []
    if "iron" in t:
        why.append("Iron-rich food: good for anemia")
    if "caffeine" in t:
        lvl = "limit"; why.append("Tea/coffee reduces iron absorption")
    if not why:
        why.append("Not a major iron source - combine with iron-rich foods")
    tips = ["Pair with vitamin C (lemon, amla, tomato) and keep tea/coffee 1 hour away from meals."]
    return lvl, why, tips


RULES = {"pcos": _rule_pcos, "thyroid": _rule_thyroid, "fatty_liver": _rule_fatty_liver, "gout": _rule_gout,
         "acidity": _rule_acidity, "celiac": _rule_celiac, "lactose": _rule_lactose, "anemia": _rule_anemia,
         "diabetes": _rule_diabetes, "hypertension": _rule_hypertension, "heart": _rule_heart,
         "weight_loss": _rule_weight, "kidney": _rule_kidney, "general": _rule_general}


OVERRIDES = {}   # (dish key, condition) -> (level, note)


def load_overrides(path):
    """Dietitian corrections. CSV columns: food,condition,verdict,note   (verdict = PROCEED / CAUTION / BAD)."""
    if not os.path.exists(path):
        return 0
    inv = {v: k for k, v in VERDICT.items()}
    n = 0
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            v = (r.get("verdict") or "").strip().upper()
            if v in inv and (r.get("condition") or "").strip() in CONDITIONS:
                food = _norm(r["food"]); OVERRIDES[(ALIASES.get(food, food), r["condition"].strip())] = (inv[v], r.get("note") or "")
                n += 1
    return n


def assess(food_name, conditions=(), servings=1.0, with_alternatives=True):
    """Nutrition + verdict for one dish. servings scales a typical serving (0.5, 1, 1.5, 2 ...)."""
    matched, base, how = lookup(food_name)
    info = _scale(base, float(servings))
    tags = info["tags"]
    conds = [c for c in conditions if c in RULES] or ["general"]
    out = {"food": food_name, "matched_as": matched, "match_type": how, "servings": float(servings),
           "nutrition": None if info["kcal"] is None else
           {k: info[k] for k in ("kcal", "protein", "carbs", "fat", "sodium", "fiber", "sugar")},
           "gi": info["gi"], "tags": sorted(tags), "estimated": how in ("category", "unknown"),
           "conditions": {}, "alternatives": [], "disclaimer": DISCLAIMER}
    if how == "unknown":
        out.update(overall="limit", verdict="CAUTION",
                   headline="CAUTION - I can’t judge this dish yet. Search for a similar dish or ask your dietitian.")
        return out
    overall = "good"
    for c in conds:
        lvl, why, tips = RULES[c](info, tags)
        ov = OVERRIDES.get((matched or ALIASES.get(_norm(food_name), _norm(food_name)), c))
        if ov:
            lvl = ov[0]; why = why + ["Dietitian note: " + ov[1]] if ov[1] else why
        if not why:
            why = ["No major concern found for this condition (approximate)."]
        out["conditions"][c] = {"label": CONDITIONS[c], "level": lvl, "verdict": VERDICT[lvl],
                                "reasons": why, "tips": tips}
        overall = _worse(overall, lvl)
    out["overall"], out["verdict"] = overall, VERDICT[overall]
    bad = [CONDITIONS[c] for c, v in out["conditions"].items() if v["level"] != "good"]
    out["headline"] = {"good": "PROCEED - this fits your selected health goals.",
                       "limit": "CAUTION - small portion or occasional only (" + "; ".join(bad) + ").",
                       "avoid": "BAD - best avoided (" + "; ".join(bad) + ")."}[overall]
    if how == "category":
        out["headline"] += " (estimated from dish type)"
    if overall != "good" and with_alternatives:
        out["alternatives"] = alternatives(food_name, conds)
    return out


def alternatives(food_name, conditions=(), n=3):
    """Dishes that PROCEED for every selected condition, most similar (shared tags) and lightest first."""
    conds = [c for c in conditions if c in RULES] or ["general"]
    me = _norm(food_name); me = ALIASES.get(me, me)
    _, base, _ = lookup(food_name)
    target = base["kcal"] or 250
    avoid_tags = {"fried", "sweet", "fast_food", "processed_meat", "refined_carb", "high_sodium", "creamy"}
    ranked = []
    for k, v in NUTRITION.items():
        tg = _derive(k, v["tags"])          # include gluten / dairy / purine / spicy flags
        if k == me or v["kcal"] < 90 or tg & avoid_tags:
            continue
        if any(RULES[c](v, tg)[0] != "good" for c in conds + ["general"]):
            continue
        ranked.append((-len(base["tags"] & tg), abs(v["kcal"] - target), k))
    return [k.title() for _, _, k in sorted(ranked)[:n]]


def dish_names():
    return sorted(NUTRITION)


# ------------------------------------------------------------------ custom (user-defined) conditions
import json, tempfile

TAG_LABELS = {
    "sweet": "Sweets / sugary", "fried": "Fried", "creamy": "Creamy / butter", "processed_meat": "Processed meat",
    "fast_food": "Fast food", "refined_carb": "Refined carbs", "high_sodium": "Very salty", "gluten": "Gluten",
    "dairy_high": "Milk-based (lactose)", "dairy_low": "Contains some dairy", "purine_high": "High purine (red meat / seafood)",
    "spicy": "Spicy", "caffeine": "Tea / coffee", "sugary_drink": "Sugary drinks", "high_gi": "High glycemic index",
}
LIMIT_LABELS = {"kcal": "calories", "carbs": "carbohydrate (g)", "sugar": "sugar (g)", "fat": "fat (g)",
                "sodium": "sodium (mg)", "protein": "protein (g)"}
BUILTIN = set(CONDITIONS)
CUSTOM = {}                                   # key -> config dict (saved in custom_conditions.json)
_CUSTOM_PATH = os.getenv("NUTRISCAN_CUSTOM") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "custom_conditions.json")


def _make_rule(cfg):
    lim, avoid, limit, label = cfg.get("limits", {}), set(cfg.get("avoid", [])), set(cfg.get("limit", [])), cfg["label"]

    def rule(i, t):
        lvl, why = "good", []
        tg = set(t) | ({"high_gi"} if i.get("gi") == "high" else set())
        for k, x in lim.items():
            v = i.get(k)
            if x and v is not None and v >= x:
                big = v >= 1.5 * x
                lvl = _worse(lvl, "avoid" if big else "limit")
                why.append(f"{'Very high' if big else 'High'} {LIMIT_LABELS[k].split(' (')[0]} ({num_(v)} vs your limit {num_(x)})")
        for g in sorted(avoid & tg):
            lvl = "avoid"; why.append(f"{TAG_LABELS[g]}: best avoided for {label}")
        for g in sorted(limit & tg):
            lvl = _worse(lvl, "limit"); why.append(f"{TAG_LABELS[g]}: keep small for {label}")
        if lvl == "good":
            why.append("Within the limits you set")
        tips = {"good": ["Fits your rules; keep portions sensible."], "limit": ["Take a smaller portion or pick a lighter alternative."],
                "avoid": ["Best skipped; see the better picks below."]}[lvl]
        return lvl, why, tips
    return rule


def num_(v):
    return str(round(v, 1))


def _register(cfg):
    k = cfg["key"]
    CONDITIONS[k] = cfg["label"]
    watch = [LIMIT_LABELS[x].split(" (")[0] for x, v in cfg.get("limits", {}).items() if v] + [TAG_LABELS[x].lower() for x in cfg.get("avoid", []) + cfg.get("limit", []) if x in TAG_LABELS]
    CONDITION_INFO[k] = (cfg.get("about") or "Custom condition.", ", ".join(watch[:6]) or "your custom rules")
    RULES[k] = _make_rule(cfg); CUSTOM[k] = cfg


def clean_condition(d):
    """Validate user input; raises ValueError with a readable message."""
    key = re.sub(r"[^a-z0-9]+", "_", str(d.get("key") or d.get("label") or "").lower()).strip("_")[:30]
    label = str(d.get("label") or "").strip()[:60]
    if len(key) < 2 or not label:
        raise ValueError("Please give the condition a name.")
    if key in BUILTIN:
        raise ValueError("That name is already a built-in condition. Choose another name.")
    lim = {}
    for k in LIMIT_LABELS:
        v = (d.get("limits") or {}).get(k)
        if v not in (None, "", 0):
            v = float(v)
            if not 0 < v <= 10000:
                raise ValueError(f"Limit for {k} must be between 0 and 10000.")
            lim[k] = v
    avoid = [t for t in d.get("avoid", []) if t in TAG_LABELS]
    limit = [t for t in d.get("limit", []) if t in TAG_LABELS and t not in avoid]
    if not (lim or avoid or limit):
        raise ValueError("Add at least one limit or one food type to avoid/limit.")
    return {"key": key, "label": label, "about": str(d.get("about") or "").strip()[:140], "limits": lim, "avoid": avoid, "limit": limit}


def _save_custom():
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(_CUSTOM_PATH) or ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(list(CUSTOM.values()), fh, indent=1, ensure_ascii=False)
    os.replace(tmp, _CUSTOM_PATH)


def upsert_condition(d):
    cfg = clean_condition(d); _register(cfg); _save_custom(); return cfg


def delete_condition(key):
    if key not in CUSTOM:
        raise KeyError(key)
    for dct in (CONDITIONS, CONDITION_INFO, RULES, CUSTOM):
        dct.pop(key, None)
    _save_custom()


def load_custom_conditions(path):
    if os.path.exists(path):
        try:
            for cfg in json.load(open(path, encoding="utf-8")):
                _register(clean_condition(cfg))
        except (ValueError, KeyError, OSError):
            pass


_HERE = os.path.dirname(os.path.abspath(__file__))
load_custom_conditions(_CUSTOM_PATH)
load_extra_csv(os.path.join(_HERE, "extra_nutrition.csv"))
load_overrides(os.path.join(_HERE, "verdict_overrides.csv"))
