"""Clean-room synthetic demonstration catalog for Verdant Pantry (168 products, 14 categories)."""

from typing import List, Tuple

# Each entry: (id, name, category, price_inr, description, is_organic, rating_profile)
# rating_profile: tuple of floats representing synthetic demo note ratings, or () for unrated.
_RAW_CATALOG: List[Tuple[int, str, str, float, str, int, Tuple[float, ...]]] = [
    # --- 1. honey (1-12) ---
    (1, "Himalayan Raw Forest Honey", "honey", 349.0, "Unfiltered wild forest honey harvested in small batches from high-altitude flora.", 1, (5.0, 4.5, 4.5, 5.0)),
    (2, "Kashmiri Acacia Blossom Honey", "honey", 479.0, "Pale, delicate monofloral acacia honey with a light sweetness suited for herbal teas.", 1, (5.0, 4.5, 5.0, 4.5)),
    (3, "Nilgiri Wildflower Honey", "honey", 295.0, "Aromatic multifloral honey with warm woody notes for everyday breakfast drizzling.", 0, (4.0, 4.5, 4.0)),
    (4, "Organic Jamun Blossom Honey", "honey", 425.0, "Dark, mineral-rich honey from jamun orchards with a mildly tangy finish.", 1, (4.5, 4.5, 5.0, 4.5)),
    (5, "Sundarbans Mangrove Honey", "honey", 389.0, "Deep amber coastal honey with brisk caramelized undertones.", 1, (4.0, 4.0, 4.5)),
    (6, "Mustard Blossom Creamed Honey", "honey", 249.0, "Slow-crystallized pale honey whipped to a smooth, spreadable consistency.", 0, (3.5, 4.0, 3.5)),
    (7, "Clover Meadow Honey", "honey", 219.0, "Mild golden honey ideal for baking, glazes, and warm milk.", 0, (3.5, 3.0, 3.5)),
    (8, "Litchi Orchard Honey", "honey", 329.0, "Fragrant seasonal honey with subtle fruity notes from northern litchi groves.", 1, (4.5, 4.0, 4.5)),
    (9, "Eucalyptus Grove Honey", "honey", 279.0, "Bold, slightly herbal honey traditionally paired with ginger infusions.", 0, (3.0, 3.0, 2.5)),
    (10, "Organic Sidr Reserve Honey", "honey", 1199.0, "Rich, velvety single-origin Sidr honey bottled unheated in glass jars.", 1, (5.0, 5.0, 4.5, 5.0)),
    (11, "Imported Manuka Active Honey", "honey", 1699.0, "Dense, earthy specialty Manuka honey packed for wellness routines.", 1, (4.5, 5.0, 4.5)),
    (12, "Coriander Blossom Honey", "honey", 265.0, "Warm spiced-floral honey collected from winter coriander fields.", 0, ()),

    # --- 2. oil (13-24) ---
    (13, "Cold-Pressed Organic Groundnut Oil", "oil", 385.0, "Unrefined wooden-pressed peanut oil with a nutty aroma for everyday tadka.", 1, (4.5, 4.5, 5.0)),
    (14, "Organic Extra Virgin Olive Oil", "oil", 899.0, "First cold-pressed olive oil with peppery finish for salads and dressings.", 1, (5.0, 4.5, 4.5, 4.5)),
    (15, "Virgin Cold-Pressed Coconut Oil", "oil", 329.0, "Fresh-extracted coconut oil from sun-dried Kerala copra.", 1, (4.5, 4.0, 4.5)),
    (16, "Kachi Ghani Mustard Oil", "oil", 269.0, "Pungent cold-pressed black mustard oil for regional curries and pickles.", 0, (4.5, 4.0, 4.0)),
    (17, "Wood-Pressed White Sesame Oil", "oil", 349.0, "Mild nutty sesame oil suited for South Indian cooking and marinades.", 1, (4.0, 4.5, 4.0)),
    (18, "Organic Flaxseed Cold-Pressed Oil", "oil", 549.0, "Unrefined flaxseed oil rich in plant omega-3s for smoothies and bowls.", 1, (4.0, 3.5, 4.0)),
    (19, "Refined Rice Bran Cooking Oil", "oil", 199.0, "Neutral high-smoke-point oil for light sautéing and pan-frying.", 0, (3.5, 3.0, 3.5)),
    (20, "Cold-Pressed Avocado Oil", "oil", 949.0, "Silky green-gold avocado oil for roasting and high-heat searing.", 0, (4.5, 4.0, 4.5)),
    (21, "Roasted Toasted Sesame Oil", "oil", 449.0, "Deep amber finishing oil pressed from roasted sesame seeds.", 0, (4.5, 5.0, 4.5)),
    (22, "Cold-Pressed Sunflower Oil", "oil", 229.0, "Light unrefined sunflower oil for daily baking and stir-fries.", 0, (2.5, 3.0, 3.0)),
    (23, "Organic A2 Cultured Bilona Ghee", "oil", 799.0, "Slow-simmered clarified butter churned from cultured curd in small batches.", 1, (5.0, 4.5, 5.0, 5.0)),
    (24, "Cold-Pressed Walnut Finishing Oil", "oil", 699.0, "Delicate nutty oil meant for drizzling over roasted vegetables.", 0, ()),

    # --- 3. nuts (25-36) ---
    (25, "Organic Kashmiri Mamra Almonds", "nuts", 649.0, "Crisp, high-oil heirloom almonds grown without synthetic sprays.", 1, (5.0, 4.5, 5.0, 4.5)),
    (26, "Whole W240 Roasted Cashews", "nuts", 429.0, "Dry-roasted jumbo cashews with a light sea-salt dusting.", 0, (4.5, 4.0, 4.0)),
    (27, "Organic Raw California Almonds", "nuts", 449.0, "Unblanched raw almonds ideal for soaking, snacking, and almond milk.", 1, (4.5, 4.5, 4.0)),
    (28, "Kashmiri Light Walnut Halves", "nuts", 499.0, "Freshly shelled pale walnut halves with low bitterness.", 1, (4.5, 4.0, 4.5)),
    (29, "Roasted Salted Pistachios", "nuts", 549.0, "Naturally split pistachios lightly roasted in small batches.", 0, (4.0, 4.5, 4.0)),
    (30, "Raw Unsalted Cashew Splits", "nuts", 359.0, "Creamy cashew pieces suited for gravies, vegan cheeses, and desserts.", 0, (4.0, 3.5, 4.0)),
    (31, "Organic Blanched Hazelnuts", "nuts", 599.0, "Skinless whole hazelnuts ready for roasting and praline spreads.", 1, (4.5, 4.5, 4.0)),
    (32, "Raw Pecan Halves", "nuts", 679.0, "Buttery pecan halves for granolas, tarts, and autumn salads.", 0, (4.0, 4.0, 3.5)),
    (33, "Brazil Nut Kernels", "nuts", 749.0, "Whole raw Brazil nuts packed in resealable freshness pouches.", 0, (3.0, 3.5, 2.5)),
    (34, "Organic Macadamia Whole Nuts", "nuts", 899.0, "Rich, creamy macadamia kernels for snacking and keto baking.", 1, (4.5, 5.0, 4.5)),
    (35, "Peppercorn Masala Cashews", "nuts", 399.0, "Crisp roasted cashews tossed with crushed black pepper and curry leaf.", 0, (3.5, 3.5, 4.0)),
    (36, "Raw Pine Nut Kernels", "nuts", 849.0, "Tender pine nuts for pesto, pilafs, and Mediterranean salads.", 0, ()),

    # --- 4. seeds (37-48) ---
    (37, "Organic Black Chia Seeds", "seeds", 249.0, "High-fiber chia seeds that gel cleanly for puddings and smoothies.", 1, (4.5, 4.5, 5.0)),
    (38, "Roasted Brown Flaxseeds", "seeds", 139.0, "Crunchy roasted alsi seeds ready to sprinkle over curd or porridge.", 1, (4.0, 4.5, 4.0)),
    (39, "Raw Green Pumpkin Seeds", "seeds", 279.0, "Hulled pepitas rich in magnesium for trail mixes and soups.", 1, (4.5, 4.5, 4.5)),
    (40, "Hulled Sunflower Seeds", "seeds", 169.0, "Mild nutty sunflower kernels for breads, salads, and snacking.", 0, (4.0, 3.5, 4.0)),
    (41, "Organic White Sesame Seeds", "seeds", 149.0, "Unpolished natural til seeds for tahini, chikki, and tempering.", 1, (4.5, 4.0, 4.5)),
    (42, "Organic Hemp Hearts", "seeds", 499.0, "Shelled hemp seeds with a soft texture and complete plant protein.", 1, (4.5, 5.0, 4.5)),
    (43, "Sweet Basil Sabja Seeds", "seeds", 119.0, "Quick-swelling basil seeds for cooling summer lemonades and falooda.", 0, (4.0, 4.0, 4.5)),
    (44, "Watermelon Seed Kernels", "seeds", 229.0, "Delicate roasted magaz kernels for kormas and energy bars.", 0, (3.5, 3.5, 3.0)),
    (45, "Black Sesame Seeds", "seeds", 179.0, "Earthy unhulled black sesame for Asian dressings and laddoos.", 1, (4.0, 4.5, 4.0)),
    (46, "Muskmelon Seed Kernels", "seeds", 215.0, "Cleanly hulled melon seeds for traditional sweets and smoothies.", 0, (2.5, 3.0, 3.0)),
    (47, "Organic Golden Flaxseeds", "seeds", 189.0, "Mild-tasting golden flaxseeds for grinding into baking mixes.", 1, (4.5, 4.0, 4.0)),
    (48, "Toasted Poppy Seeds", "seeds", 289.0, "Aromatic white khus-khus seeds for curries and pastries.", 0, ()),

    # --- 5. grains (49-60) ---
    (49, "Organic White Quinoa", "grains", 299.0, "Pre-washed organic quinoa that cooks fluffy in 15 minutes.", 1, (4.5, 5.0, 4.5)),
    (50, "Jumbo Rolled Oats", "grains", 165.0, "Whole-grain steamed oats ideal for overnight oats and porridge.", 0, (4.5, 4.0, 4.5)),
    (51, "Organic Aged Brown Basmati Rice", "grains", 189.0, "Long-grain whole brown basmati with a nutty, fragrant finish.", 1, (4.5, 4.5, 4.5)),
    (52, "Steel-Cut Irish Style Oats", "grains", 199.0, "Coarse-cut whole oats delivering a hearty, chewy breakfast bowl.", 0, (4.0, 3.5, 4.0)),
    (53, "Organic Finger Millet (Ragi) Flour", "grains", 129.0, "Stone-milled calcium-rich ragi flour for rotis, dosas, and malt.", 1, (4.5, 5.0, 4.5)),
    (54, "Foxtail Millet (Kangni)", "grains", 145.0, "Unpolished minor millet suited for upma, khichdi, and pilafs.", 1, (4.0, 4.5, 4.0)),
    (55, "Organic Red Rice (Matta)", "grains", 159.0, "Nutritious parboiled red rice with earthy depth for coastal meals.", 1, (4.5, 4.0, 4.5)),
    (56, "Broken Wheat Dalia", "grains", 95.0, "Coarse cracked whole wheat for savory vegetable porridge.", 0, (3.5, 4.0, 3.5)),
    (57, "Organic Amaranth Grain (Rajgira)", "grains", 169.0, "Tiny ancient grain suited for popping, porridges, and fasting recipes.", 1, (4.0, 4.0, 3.5)),
    (58, "Pearl Barley (Jau)", "grains", 115.0, "Tender pearled barley for comforting soups and winter stews.", 0, (3.0, 3.0, 2.5)),
    (59, "Organic Little Millet (Kutki)", "grains", 155.0, "Light, quick-cooking heritage millet for everyday rice swaps.", 1, (4.5, 4.5, 4.0)),
    (60, "Toasted Buckwheat Groats", "grains", 249.0, "Nutty gluten-free kasha groats for warm bowls and pilafs.", 0, ()),

    # --- 6. tea (61-72) ---
    (61, "Organic Japanese Sencha Green Tea", "tea", 349.0, "Crisp steamed green tea leaves with fresh grassy umami notes.", 1, (5.0, 4.5, 4.5)),
    (62, "Darjeeling First Flush Whole Leaf", "tea", 499.0, "Delicate floral spring-harvest black tea from high-elevation gardens.", 1, (5.0, 5.0, 4.5)),
    (63, "Whole Chamomile Blossom Infusion", "tea", 225.0, "Caffeine-free dried chamomile flowers for calm evening steeping.", 0, (4.0, 4.5, 4.0)),
    (64, "Assam Orthodox Malty Black Tea", "tea", 279.0, "Full-bodied second-flush Assam leaves great with or without milk.", 0, (4.5, 4.0, 4.5)),
    (65, "Organic Tulsi Ginger Green Tea", "tea", 239.0, "Warming blend of holy basil, dried ginger, and whole green tea.", 1, (4.5, 4.5, 4.0)),
    (66, "Ceremonial Uji Matcha Powder", "tea", 899.0, "Vibrant stone-ground shade-grown matcha for whisked lattes.", 1, (5.0, 4.5, 5.0)),
    (67, "Peppermint Spearmint Herbal Blend", "tea", 215.0, "Cooling caffeine-free mint leaves for post-meal digestion.", 0, (4.0, 4.0, 3.5)),
    (68, "Nilgiri Spiced Masala Chai", "tea", 245.0, "Strong CTC tea blended with cardamom, cinnamon, and clove.", 0, (4.5, 4.0, 4.0)),
    (69, "Organic Hibiscus Rosehip Tisane", "tea", 259.0, "Ruby-tart floral infusion enjoyable both hot and iced.", 1, (3.5, 4.0, 3.5)),
    (70, "Oolong Roasted Leaf Tea", "tea", 399.0, "Semi-oxidized rolled oolong with toasted stone-fruit aroma.", 0, (3.0, 2.5, 3.5)),
    (71, "Organic Kangra White Tea", "tea", 599.0, "Minimally processed silver-needle buds with honeyed sweetness.", 1, (4.5, 5.0, 4.5)),
    (72, "Lemongrass Verbena Loose Infusion", "tea", 199.0, "Bright citrusy herbal blend dried without added flavorings.", 0, ()),

    # --- 7. coffee (73-84) ---
    (73, "Organic Chikmagalur Arabica Beans", "coffee", 549.0, "Single-estate medium roast whole beans with cocoa and berry notes.", 1, (5.0, 4.5, 5.0, 4.5)),
    (74, "Dark Roast Espresso Blend", "coffee", 429.0, "Bold chocolatey roast ground fine for moka pot and espresso.", 0, (4.0, 4.0, 4.0)),
    (75, "Coorg Shade-Grown Filter Grind", "coffee", 349.0, "Traditional 80-20 Arabica-chicory blend for South Indian filter coffee.", 0, (4.5, 4.5, 4.5)),
    (76, "Organic Ethiopian Yirgacheffe Roast", "coffee", 649.0, "Light-medium floral Arabica beans suited for pour-over brewing.", 1, (5.0, 4.5, 4.5)),
    (77, "Cold Brew Coarse Ground Blend", "coffee", 399.0, "Low-acidity caramel roast pre-ground coarse for 16-hour cold steep.", 0, (4.5, 4.0, 4.5)),
    (78, "Organic Swiss Water Decaf Beans", "coffee", 599.0, "Chemical-free decaffeinated medium roast with nutty body.", 1, (4.0, 4.5, 4.0)),
    (79, "Freeze-Dried Instant Arabica", "coffee", 299.0, "100% pure soluble coffee crystals for quick morning cups.", 0, (3.5, 3.0, 3.5)),
    (80, "Monsoon Malabar Whole Bean", "coffee", 489.0, "Low-acid, heavy-bodied coastal monsoon-aged Indian Arabica.", 0, (4.5, 4.0, 4.5)),
    (81, "Hazelnut Flavored Ground Roast", "coffee", 369.0, "Medium-roast coffee infused with natural roasted hazelnut essence.", 0, (3.0, 2.5, 3.0)),
    (82, "Organic Peaberry Medium Roast", "coffee", 579.0, "Hand-sorted peaberry beans delivering bright citrus acidity.", 1, (4.5, 5.0, 4.5)),
    (83, "French Press Coarse Arabica", "coffee", 449.0, "Balanced medium-dark grind calibrated for immersion presses.", 0, (4.0, 4.0, 4.0)),
    (84, "Organic Araku Valley Whole Bean", "coffee", 529.0, "Tribal-cooperative highland coffee with toasted almond finish.", 1, ()),

    # --- 8. snacks (85-96) ---
    (85, "Organic Honey Almond Granola", "snacks", 329.0, "Baked rolled oats clustered with wild honey, almonds, and cranberries.", 1, (4.5, 4.5, 4.5)),
    (86, "Unsweetened Organic Dried Mango", "snacks", 249.0, "Chewy sun-dried Alphonso mango strips with zero added sugar.", 1, (5.0, 4.5, 4.5)),
    (87, "Lightly Salted Brown Rice Cakes", "snacks", 149.0, "Crisp popped whole-grain rice cakes for savory or nut-butter toppings.", 0, (4.0, 3.5, 4.0)),
    (88, "Roasted Foxnut Makhana (Ghee & Pepper)", "snacks", 179.0, "Slow-popped lotus seeds seasoned with bilona ghee and black pepper.", 1, (4.5, 5.0, 4.5)),
    (89, "Classic Nut & Berry Trail Mix", "snacks", 279.0, "Energy mix of almonds, pumpkin seeds, raisins, and dark cacao nibs.", 0, (3.5, 4.0, 3.5)),
    (90, "Baked Ragi & Flaxseed Crackers", "snacks", 165.0, "Thin, crunchy millet crackers baked with rosemary and sea salt.", 1, (4.5, 4.0, 4.5)),
    (91, "70% Dark Chocolate Almond Bark", "snacks", 299.0, "Single-origin dark couverture chocolate studded with roasted almonds.", 0, (4.5, 4.5, 5.0)),
    (92, "Spiced Chickpea Puffs", "snacks", 119.0, "Air-puffed besan snacks dusted with cumin and dry mango powder.", 0, (3.0, 3.5, 2.5)),
    (93, "Organic Medjool Dates Pack", "snacks", 449.0, "Soft, caramel-sweet whole dates ideal for pre-workout energy.", 1, (5.0, 4.5, 4.5)),
    (94, "Peanut Jaggery Chikki Bites", "snacks", 135.0, "Traditional crisp roasted-peanut squares bound with organic jaggery.", 1, (4.5, 4.0, 4.5)),
    (95, "Sea Salt Kettle Corn", "snacks", 129.0, "Lightly popped non-GMO corn kernels with cane sugar and sea salt.", 0, (3.0, 3.0, 3.5)),
    (96, "Freeze-Dried Strawberry Crisps", "snacks", 269.0, "100% pure fruit slices dried crisp with no preservatives.", 1, ()),

    # --- 9. dairy-alt (97-108) ---
    (97, "Organic Unsweetened Almond Milk", "dairy-alt", 220.0, "Smooth calcium-fortified almond beverage with zero added sugar.", 1, (4.5, 4.5, 4.5)),
    (98, "Barista Oat Milk", "dairy-alt", 195.0, "Creamy oat drink formulated to steam and micro-foam cleanly in coffee.", 0, (4.5, 4.0, 4.5)),
    (99, "Organic Full-Fat Coconut Milk", "dairy-alt", 145.0, "Rich culinary coconut milk ideal for Thai and coastal curries.", 1, (4.5, 4.5, 4.5)),
    (100, "Unsweetened High-Protein Soy Milk", "dairy-alt", 120.0, "Clean-label soy beverage delivering 8g plant protein per serving.", 0, (4.0, 3.5, 3.5)),
    (101, "Organic Cashew Creamer", "dairy-alt", 245.0, "Velvety plain cashew milk suited for chai, coffee, and soups.", 1, (4.5, 4.0, 4.5)),
    (102, "Light Coconut Beverage Carton", "dairy-alt", 165.0, "Refreshing low-calorie drinking coconut milk for smoothies.", 0, (3.5, 4.0, 3.5)),
    (103, "Organic Millet & Oat Drink", "dairy-alt", 185.0, "Nut-free, soy-free grain beverage naturally sweetened by enzymes.", 1, (4.0, 4.5, 4.0)),
    (104, "Vegan Cultured Oat Yogurt", "dairy-alt", 149.0, "Tangy probiotic fermented oat cup for parfaits and dips.", 0, (3.0, 2.5, 3.5)),
    (105, "Organic Tofu Firm Block", "dairy-alt", 110.0, "Pressed non-GMO soy paneer for grilling, curries, and stir-fries.", 1, (4.5, 4.5, 4.0)),
    (106, "Pistachio Barista Milk", "dairy-alt", 275.0, "Subtly nutty green pistachio milk crafted for iced matcha and espresso.", 0, (4.5, 4.0, 4.5)),
    (107, "Vanilla Bean Almond Milk", "dairy-alt", 235.0, "Lightly sweetened almond milk infused with Madagascar vanilla.", 0, (3.5, 3.5, 4.0)),
    (108, "Organic Coconut Whipping Cream", "dairy-alt", 199.0, "High-fat chilled coconut cream that whips into peaks for desserts.", 1, ()),

    # --- 10. spices (109-120) ---
    (109, "Organic Lakadong Turmeric Powder", "spices", 179.0, "High-curcumin single-origin Meghalaya turmeric ground in cool mills.", 1, (5.0, 5.0, 4.5, 5.0)),
    (110, "Tellicherry Garbled Black Pepper", "spices", 249.0, "Large, oil-rich whole black peppercorns for freshly cracked heat.", 1, (4.5, 5.0, 4.5)),
    (111, "Idukki Green Cardamom Pods", "spices", 349.0, "Bold 8mm aromatic green elaichi pods for chai and biryanis.", 1, (5.0, 4.5, 4.5)),
    (112, "Whole Jeera (Cumin Seeds)", "spices", 139.0, "Cleanly sorted earthy cumin seeds for daily Indian tempering.", 0, (4.0, 4.5, 4.0)),
    (113, "Organic Ceylon Cinnamon Sticks", "spices", 229.0, "Delicate true cinnamon quills with sweet, citrusy warmth.", 1, (4.5, 4.5, 4.0)),
    (114, "Kashmiri Lal Mirch Powder", "spices", 159.0, "Vibrant mild red chili powder prized for natural crimson color.", 0, (4.5, 4.0, 4.5)),
    (115, "Organic Coriander Seed Powder", "spices", 115.0, "Freshly milled dhania powder with bright lemony undertones.", 1, (4.0, 4.0, 4.5)),
    (116, "Whole Cloves (Laung)", "spices", 189.0, "Intact oil-rich clove buds for spice blends and mulled infusions.", 0, (4.0, 3.5, 4.0)),
    (117, "Small-Batch Garam Masala", "spices", 195.0, "Slow-roasted blend of 11 whole spices ground fresh for curries.", 1, (4.5, 4.5, 5.0)),
    (118, "Smoked Spanish Paprika", "spices", 219.0, "Wood-smoked sweet paprika for roasted potatoes and marinades.", 0, (3.0, 3.5, 3.0)),
    (119, "Organic Fenugreek Leaves (Kasuri Methi)", "spices", 95.0, "Sun-dried aromatic methi leaves for finishing dals and gravies.", 1, (4.5, 4.0, 4.5)),
    (120, "Whole Star Anise Pods", "spices", 169.0, "Intact eight-pointed star anise for biryanis and broths.", 0, ()),

    # --- 11. legumes (121-132) ---
    (121, "Organic Unpolished Toor Dal", "legumes", 189.0, "Naturally dried split pigeon peas with no oil or marble-powder polish.", 1, (4.5, 5.0, 4.5)),
    (122, "Organic Yellow Moong Dal", "legumes", 169.0, "Quick-cooking split mung beans ideal for light khichdi and soups.", 1, (4.5, 4.5, 4.0)),
    (123, "Kabuli Chickpeas (White Chana)", "legumes", 155.0, "Plump, creamy chickpeas for hummus, salads, and chole.", 0, (4.0, 4.5, 4.0)),
    (124, "Organic Red Rajma (Jammu Kidney Beans)", "legumes", 179.0, "Small, thin-skinned hill rajma that cooks creamy and rich.", 1, (5.0, 4.5, 4.5)),
    (125, "Whole Black Urad Dal", "legumes", 165.0, "Traditional whole black lentils suited for slow-simmered dal makhani.", 0, (4.5, 4.0, 4.5)),
    (126, "Organic Red Masoor Dal", "legumes", 145.0, "Split red lentils that break down fast into comforting soups.", 1, (4.0, 4.5, 4.0)),
    (127, "Whole Green Moong Beans", "legumes", 159.0, "High-germination whole mung beans great for fresh sprouting.", 1, (4.5, 4.5, 4.5)),
    (128, "Brown Kala Chana", "legumes", 129.0, "Nutty desi chickpeas rich in fiber for curries and chaats.", 0, (4.0, 3.5, 4.0)),
    (129, "Organic Chana Dal (Split Bengal Gram)", "legumes", 149.0, "Firm, mildly sweet split chickpeas for dal fry and parathas.", 1, (4.0, 4.0, 4.5)),
    (130, "French Green Puy-Style Lentils", "legumes", 249.0, "Peppery slate-green lentils that hold their shape in warm salads.", 0, (3.0, 3.0, 3.5)),
    (131, "Black-Eyed Peas (Lobia)", "legumes", 139.0, "Tender cream-colored beans with earthy flavor for stews.", 0, (3.5, 4.0, 3.5)),
    (132, "Organic Horse Gram (Kulthi)", "legumes", 135.0, "Traditional protein-rich heirloom pulse for rasam and soups.", 1, ()),

    # --- 12. condiments (133-144) ---
    (133, "Raw Organic Apple Cider Vinegar", "condiments", 299.0, "Unfiltered fermented Himalayan apple vinegar with live mother.", 1, (4.5, 5.0, 4.5)),
    (134, "Creamy Unsweetened Peanut Butter", "condiments", 249.0, "100% roasted peanuts stone-ground with no palm oil or sugar.", 1, (4.5, 4.5, 4.5)),
    (135, "Stone-Ground White Sesame Tahini", "condiments", 349.0, "Silky pure sesame paste for hummus, dressings, and drizzles.", 1, (4.5, 4.5, 4.0)),
    (136, "Organic Tamari Gluten-Free Soy Sauce", "condiments", 379.0, "Naturally brewed rich soy sauce aged without wheat.", 1, (4.5, 4.0, 4.5)),
    (137, "Aged Modena Balsamic Vinegar", "condiments", 649.0, "Thick, sweet-tart grape must vinegar for caprese and glazes.", 0, (4.5, 5.0, 4.5)),
    (138, "Almond & Chia Seed Butter", "condiments", 499.0, "Crunchy roasted almond spread enriched with whole chia seeds.", 1, (4.5, 4.0, 4.5)),
    (139, "Whole-Grain Dijon Mustard", "condiments", 269.0, "Tangy coarse mustard seed condiment for sandwiches and vinaigrettes.", 0, (4.0, 4.0, 3.5)),
    (140, "Sun-Dried Tomato & Basil Pesto", "condiments", 329.0, "Savory Italian-style spread crafted with olive oil and cashews.", 0, (4.0, 4.5, 4.0)),
    (141, "Fermented Chili Garlic Sauce", "condiments", 229.0, "Punchy small-batch hot sauce with fermented red chilies.", 0, (3.0, 3.5, 2.5)),
    (142, "Organic Tamarind Concentrate Paste", "condiments", 149.0, "Seedless tangy imli paste ready for chutneys and sambar.", 1, (4.5, 4.0, 4.5)),
    (143, "Crispy Roasted Garlic Chili Oil", "condiments", 359.0, "Umami-packed chili crisp infused with shallots and sesame.", 0, (5.0, 4.5, 5.0)),
    (144, "Organic Coconut Aminos", "condiments", 399.0, "Soy-free savory seasoning fermented from coconut blossom sap.", 1, ()),

    # --- 13. pasta (145-156) ---
    (145, "Organic Whole Wheat Penne Rigate", "pasta", 189.0, "Bronze-die extruded whole durum pasta that grips sauces cleanly.", 1, (4.5, 4.5, 4.0)),
    (146, "Artisanal Durum Semolina Spaghetti", "pasta", 199.0, "Slow-dried Italian-style spaghetti with firm al-dente bite.", 0, (4.5, 4.0, 4.5)),
    (147, "Organic Red Lentil Fusilli", "pasta", 259.0, "Single-ingredient gluten-free legume pasta high in plant protein.", 1, (4.5, 4.5, 4.5)),
    (148, "Chickpea Flour Maccheroni", "pasta", 249.0, "Nutty high-fiber chickpea pasta for hearty baked dishes.", 1, (4.0, 4.0, 3.5)),
    (149, "Organic Buckwheat Soba Noodles", "pasta", 289.0, "Tender Japanese-style buckwheat noodles for cold salads and broths.", 1, (4.5, 5.0, 4.5)),
    (150, "Flat Pad Thai Rice Noodles", "pasta", 169.0, "Silky steamed rice ribbons that soak up tamarind and peanut sauces.", 0, (4.0, 4.5, 4.0)),
    (151, "Millet & Herb Vermicelli (Sevai)", "pasta", 129.0, "Non-sticky multi-millet vermicelli for quick morning upma.", 1, (4.5, 4.0, 4.5)),
    (152, "Spinach & Semolina Farfalle", "pasta", 229.0, "Bow-tie pasta naturally tinted with dehydrated spinach puree.", 0, (3.5, 3.5, 4.0)),
    (153, "Gluten-Free Brown Rice Lasagna", "pasta", 319.0, "No-boil whole-grain rice sheets for layered vegetable bakes.", 0, (3.0, 2.5, 3.0)),
    (154, "Organic Quinoa Elbow Macaroni", "pasta", 269.0, "Kid-friendly gluten-free elbows made from corn and quinoa.", 1, (4.0, 4.5, 4.0)),
    (155, "Ramen Millet Wheat-Free Noodles", "pasta", 195.0, "Air-dried springy noodle cakes with zero palm oil or seasoning packets.", 0, (4.5, 4.0, 4.5)),
    (156, "Organic Einkorn Wheat Tagliatelle", "pasta", 349.0, "Ancient-grain ribbon nests with golden color and rich flavor.", 1, ()),

    # --- 14. sweeteners (157-168) ---
    (157, "Organic Kolhapur Jaggery Powder", "sweeteners", 125.0, "Chemical-free golden gur powder easy to spoon into tea and desserts.", 1, (4.5, 5.0, 4.5)),
    (158, "Pure Grade-A Maple Syrup", "sweeteners", 699.0, "Single-tree tapped amber maple syrup for pancakes and glazes.", 1, (5.0, 4.5, 5.0)),
    (159, "Organic Coconut Blossom Sugar", "sweeteners", 239.0, "Low-glycemic caramel-toned crystals harvested from coconut nectar.", 1, (4.5, 4.5, 4.0)),
    (160, "Unrefined Organic Date Syrup", "sweeteners", 299.0, "Thick whole-date nectar rich in iron for smoothies and oatmeal.", 1, (4.5, 4.0, 4.5)),
    (161, "Raw Blue Agave Nectar", "sweeteners", 389.0, "Neutral-tasting liquid sweetener that dissolves instantly in cold drinks.", 0, (4.0, 3.5, 4.0)),
    (162, "Palm Jaggery (Karupatti) Blocks", "sweeteners", 189.0, "Traditional dark palm-sap blocks prized for South Indian sweets.", 0, (4.5, 4.5, 4.5)),
    (163, "Organic Raw Cane Muscovado Sugar", "sweeteners", 165.0, "Moist, molasses-rich unrefined cane sugar for cookies and brownies.", 1, (4.5, 4.0, 4.5)),
    (164, "Monk Fruit & Erythritol Blend", "sweeteners", 449.0, "Zero-calorie 1:1 sugar replacement with clean sweet finish.", 0, (3.5, 4.0, 3.5)),
    (165, "Organic Green Stevia Leaf Powder", "sweeteners", 219.0, "Pure crushed dried stevia leaves with zero synthetic fillers.", 1, (3.0, 2.5, 3.0)),
    (166, "Desi Khand (Unbleached Raw Sugar)", "sweeteners", 115.0, "Traditional sulphur-free cane crystals for daily kitchen use.", 0, (4.5, 4.0, 4.0)),
    (167, "Organic Brown Rice Malt Syrup", "sweeteners", 279.0, "Mild, low-fructose malty syrup for granola bars and glazes.", 1, (4.0, 3.5, 4.0)),
    (168, "Pure Bourbon Vanilla Sugar", "sweeteners", 259.0, "Fine raw cane sugar cured with crushed whole vanilla pods.", 0, ()),
]

_DEMO_REVIEWER_NAMES: tuple[str, ...] = (
    "Aarav Sharma",
    "Priya Verma",
    "Rohan Mehta",
    "Ananya Gupta",
    "Arjun Patel",
    "Sneha Joshi",
    "Aditya Singh",
    "Neha Agarwal",
    "Rahul Kulkarni",
    "Isha Jain",
    "Vikram Nair",
    "Divya Iyer",
    "Karthik Subramanian",
    "Meera Krishnan",
    "Siddharth Rao",
    "Pooja Deshmukh",
    "Nikhil Malhotra",
    "Kavita Reddy",
    "Varun Menon",
    "Shruti Chatterjee",
    "Amitabh Sen",
    "Ritu Banerjee",
    "Pranav Gokhale",
    "Tanvi Bhardwaj",
    "Manish Tiwari",
    "Swati Mishra",
    "Deepak Choudhary",
    "Nandini Pillai",
    "Harshvardhan Kapoor",
    "Aishwarya Hegde",
    "Gaurav Khanna",
    "Simran Kaur",
    "Abhishek Srivastava",
    "Pallavi Saxena",
    "Suresh Bhat",
    "Lavanya Venkataraman",
    "Kunal Bansal",
    "Rashmi Deshpande",
    "Vivek Shetty",
    "Sonia Kapoor",
    "Rajeshwar Prasad",
    "Aditi Mukherjee",
    "Tarun Chopra",
    "Bhavna Trivedi",
    "Mayank Chauhan",
    "Keerthi Narayanan",
    "Devansh Parekh",
    "Shilpa Gokani",
    "Yashwant Pawar",
    "Aparna Ghosh",
    "Sandeep Mahajan",
    "Rekha Sundaram",
    "Akash Pandey",
    "Mitali Shah",
    "Nitin Kulkarni",
    "Gayatri Nambiar",
    "Pankaj Dubey",
    "Sonali Patwardhan",
    "Harishankar Menon",
    "Jhanvi Solanki",
)

_SAMPLE_NOTES = {
    5: [
        "Arrived well-sealed with fresh aroma and consistent texture.",
        "Worked great in everyday cooking and stored cleanly.",
        "Matched the description well; would pick up again.",
        "Clean flavor and sturdy packaging for pantry storage.",
    ],
    4: [
        "Solid pantry staple with good packaging.",
        "Worked well in daily recipes with a mild, pleasant flavor.",
        "Reliable quality for regular home cooking.",
        "Good value for the pack size and freshness.",
    ],
    3: [
        "Decent for basic cooking, though the aroma is fairly mild.",
        "Acceptable overall, though nothing standout.",
        "Needed a bit more seasoning in our dish.",
        "Fine for occasional use, average texture.",
    ],
    2: [
        "Felt a little underwhelming compared with similar pantry items.",
        "Texture was slightly uneven across the pack.",
        "Flavor was flatter than expected for the price.",
    ],
    1: [
        "Did not meet expectations for the price point.",
    ],
}

# Varied integer (1-5) rating profiles by offset within each 12-item category:
# - 3 per category (42 total, 25%) have 3-4 reviews
# - 3 per category (42 total, 25%) have 1-2 reviews
# - 6 per category (84 total, 50%) have 0 reviews
_VARIED_PROFILES_BY_OFFSET: tuple[tuple[int, ...], ...] = (
    (5, 5, 5, 4),   # 0: 4 reviews (avg 4.75) — #1 stays 4.75
    (5, 4, 3),      # 1: 3 reviews (avg 4.00)
    (4, 3, 2, 4),   # 2: 4 reviews (avg 3.25)
    (5, 4),         # 3: 2 reviews (avg 4.50)
    (3, 2),         # 4: 2 reviews (avg 2.50)
    (4,),           # 5: 1 review  (avg 4.00)
    (),             # 6: 0 reviews
    (),             # 7: 0 reviews
    (),             # 8: 0 reviews
    (),             # 9: 0 reviews
    (),             # 10: 0 reviews
    (),             # 11: 0 reviews — #12 stays unrated
)


def get_seed_products() -> List[Tuple[int, str, str, float, str, int]]:
    """Return deterministic (id, name, category, price, description, is_organic) tuples."""
    return [(pid, name, cat, price, desc, org) for pid, name, cat, price, desc, org, _ in _RAW_CATALOG]


def get_seed_reviews() -> List[Tuple[int, int, int, str, str]]:
    """Return deterministic (id, product_id, rating, reviewer_name, review_text) demo fixtures.

    Distribution across the 168 products: ~25% multi-review, ~25% 1-2 reviews, ~50% unrated.
    """
    reviews: List[Tuple[int, int, int, str, str]] = []
    review_id = 1
    for pid, name, category, _, _, _, _ in _RAW_CATALOG:
        # Rotate non-1/12 offsets slightly across categories while preserving exact 3/3/6 split per aisle.
        cat_shift = ((pid - 1) // 12) % 3
        pos_in_cat = (pid - 1) % 12
        if pid == 1:
            ratings = (5, 5, 5, 4)
        elif pid == 12:
            ratings = ()
        else:
            offset = (pos_in_cat + cat_shift) % 12
            # Keep #1 and #12 slots deterministic in category 0 even with shift
            if pid <= 12:
                offset = pos_in_cat
            ratings = _VARIED_PROFILES_BY_OFFSET[offset]

        for idx, rating in enumerate(ratings):
            templates = _SAMPLE_NOTES[rating]
            note = templates[(pid + idx) % len(templates)]
            reviewer = _DEMO_REVIEWER_NAMES[(pid * 7 + idx * 13) % len(_DEMO_REVIEWER_NAMES)]
            reviews.append((review_id, pid, rating, reviewer, note))
            review_id += 1
    return reviews
