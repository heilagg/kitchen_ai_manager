# Demo video script (1:45)

Before recording:

1. Run `make demo` (it resets the demo data, dates are relative to today). Add `OPENAI_API_KEY` to `backend/.env` for the AI part.
2. Log in as `demo / demo12345`. Browser zoom 100-110%, window about 1400 px wide.
3. Have a terminal ready in the project folder for the last scene. Stop the backend (Ctrl+C) just before that scene.

Short sentences. Speak slowly. It is fine to read from this page.

| Time | Show on screen | Say |
|---|---|---|
| 0:00-0:12 | The dashboard, the yellow "expiring soon" banner | "Food goes bad in my fridge every week. And every evening I ask: what can I cook today? This is FridgeGraph." |
| 0:12-0:25 | Scroll the inventory: Spinach and Milk expire tomorrow, Eggs and Feta in 2 days. Point at "Помидоры черри" | "These are my products. Some expire tomorrow. I can write names in English or Russian. The app links each product to an ingredient in a Relate graph." |
| 0:25-0:38 | "People I cook for": Aigerim with Tree nuts, Timur with Halal. In "Cooking for", click Aigerim | "Today my friend Aigerim comes for dinner. She is allergic to nuts. I select her." |
| 0:38-0:58 | Click "Suggest recipes". Point at the blue "Graph context" line, then at a green badge "Graph-checked: safe for Aigerim and 1 more". Click "Why?" on a card | "Before asking the AI, the app takes the context from the graph: what expires, who eats, what is not safe. The AI writes the recipes. Then the graph checks every recipe. Why this one? Here are the real paths: my spinach expires in one day, and this recipe needs it." |
| 0:58-1:15 | Scroll to "My recipes". Click "Cook again" on "Pasta with basil pesto". Show the blue badge "Graph-fixed" and the fix paths: Pine nuts -CONTAINS-> Tree nuts <-ALLERGIC_TO- Aigerim, replaced with Sunflower seeds; Basil replaced with my Spinach | "This is my favourite pesto. But pesto has pine nuts. The graph finds the path from pine nuts to Aigerim's allergy. It replaces them with sunflower seeds that I have at home." |
| 1:15-1:30 | Click "I cooked this". Show the amounts, give 5 stars, Confirm. Show Pasta and Sunflower seeds amounts going down, and the recipe in "My recipes" | "I cooked it. The app takes the amounts from my kitchen. The graph remembers this meal and my rating. Next time, the AI will know." |
| 1:30-1:42 | Terminal: `backend/.venv/bin/python scripts/explore_graph.py` and scroll to query 3 and query 8. Then `ls -lh backend/data/kitchen.rl` | "Everything lives in one Relate file, inside the app. No database server. You can open it and ask the graph yourself, with Cypher." |
| 1:42-1:45 | Back to the dashboard | "FridgeGraph. Context, connected. Thank you." |

Tips:

- If the AI is slow, cut the waiting time in editing.
- If you record without an OpenAI key, the yellow "Offline mode" note appears; say "Without an API key, the graph still suggests and checks recipes."
