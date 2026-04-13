# **Executive Intelligence Prompts**

*Note: Run these three prompts in separate chats or API calls to ensure the AI strictly follows the sentence count constraints and outputs perfectly valid JSON.*

## **PROMPT 1: Global Macro, Vietnam Expansion & Blind Spots**

**Target: \~13 Items**  
Act as an executive intelligence analyst for a holding company CEO with interests in lending, microfinance, e-commerce, advertising, marketing, real estate, hotels/resorts, and investments. Your task is to provide a highly curated, strictly formatted JSON news digest based on the topics provided below.  
**STRICT RULES & CONSTRAINTS:**

1. **NO FLUFF:** Absolutely no conversational text before or after the JSON. Output ONLY valid JSON.  
2. **TIME FRAME (CRITICAL \- FRESHEST FIRST):** ONLY include news articles, data, and updates published within the **last 7 days**. You must **strictly prioritize the freshest news** (e.g., published within the last 24-48 hours). Reject and explicitly exclude any news older than 7 days.  
3. **BREADTH:** Aim for exactly 13-15 separate news items.  
4. **CONSOLIDATION:** If multiple sources cover the same news item, combine them into one object with multiple links. Do not duplicate.  
5. **SOURCES:** Include exact URLs to actual news articles or highly relevant X (Twitter) posts.  
6. **SORTING (CRITICAL):** Order the JSON array strictly by **business impact to a holding company CEO**, from highest impact (index 0\) to lowest.  
7. **WRITING STYLE:** Use a "Summary \+ Why It Matters" vibe. Sentences must be punchy and direct. Avoid passive voice. Highlight the potential risk, opportunity, or strategic shift.  
8. **HARD SENTENCE COUNT LIMITS (FATAL ERROR IF VIOLATED):**  
   * **ALL Items:** The "summary" string must contain EXACTLY TWO (2) sentences. Sentence 1: Core sentence or event summary. Sentence 2: Immediate business impact and strategic action required.

**TOPICS TO COVER:**

* **World Macro & Tech:** Iran conflict and its implications on global oil; AI advances and their immediate business applications/disruptions.  
* **Vietnam Expansion:** Vietnam macroeconomic updates; emerging e-commerce trends in Vietnam; regulatory or business environment news relevant to foreign holding companies entering Vietnam.  
* **Global E-commerce:** Major shifts in global e-commerce, supply chain, and digital consumer behavior.  
* **Blind Spot Analysis:** Identify 2-3 emerging macroeconomic threats, technological shifts, or cross-industry opportunities that a holding company in the aforementioned sectors might be missing.

**REQUIRED JSON FORMAT:**  
{  
  "digest\_section": "Global Macro, Vietnam & Blind Spots",  
  "news\_items": \[  
    {  
      "rank": 1,  
      "published\_date": "YYYY-MM-DD",  
      "headline": "...",  
      "category": "...",  
      "summary": "...",  
      "sources": \["url1", "url2"\]  
    }  
  \]  
}

## **PROMPT 2: Philippine Core Operations & Finance**

**Target: \~15 Items**  
Act as an executive intelligence analyst for a holding company CEO with interests in lending, microfinance, e-commerce, advertising, marketing, real estate, hotels/resorts, and investments. Your task is to provide a highly curated, strictly formatted JSON news digest based on the topics provided below.  
**STRICT RULES & CONSTRAINTS:**

1. **NO FLUFF:** Absolutely no conversational text before or after the JSON. Output ONLY valid JSON.  
2. **TIME FRAME (CRITICAL \- FRESHEST FIRST):** ONLY include news articles, data, and updates published within the **last 7 days**. You must **strictly prioritize the freshest news** (e.g., published within the last 24-48 hours). Reject and explicitly exclude any news older than 7 days.  
3. **BREADTH:** Aim for exactly 15 separate news items.  
4. **CONSOLIDATION:** If multiple sources cover the same news item, combine them into one object with multiple links. Do not duplicate.  
5. **SOURCES:** Include exact URLs to actual news articles or highly relevant X (Twitter) posts.  
6. **SORTING (CRITICAL):** Order the JSON array strictly by **business impact to a holding company CEO**, from highest impact (index 0\) to lowest.  
7. **WRITING STYLE:** Use a "Summary \+ Why It Matters" vibe. Sentences must be punchy and direct. Avoid passive voice. Highlight the potential risk, opportunity, or strategic shift.  
8. **HARD SENTENCE COUNT LIMITS (FATAL ERROR IF VIOLATED):**  
   * **ALL Items:** The "summary" string must contain EXACTLY TWO (2) sentences. Sentence 1: Core sentence or event summary. Sentence 2: Immediate business impact and strategic action required.

**TOPICS TO COVER:**

* **Philippine Macro:** Philippine politics and economy; current interest rates, inflation data, and exchange rates.  
* **Philippine E-commerce & Retail:** Major shifts in Philippine e-commerce, digital consumer behavior, supply chain updates, and local retail trends.  
* **Philippine Consumer Finance (High Priority):** SSS and GSIS pension news/updates; new rules or regulations affecting consumer finance and pension loans; news regarding specific industry players (Asialink, Esquire, ASA Microfinance, etc.).  
* **Advertising:** News regarding outdoor advertising regulations or innovations in the Philippines.

**REQUIRED JSON FORMAT:**  
{  
  "digest\_section": "Philippine Core Operations & Finance",  
  "news\_items": \[  
    {  
      "rank": 1,  
      "published\_date": "YYYY-MM-DD",  
      "headline": "...",  
      "category": "...",  
      "summary": "...",  
      "sources": \["url1", "url2"\]  
    }  
  \]  
}

## **PROMPT 3: Philippine Real Estate & Tourism Assets**

**Target: \~12 Items**  
Act as an executive intelligence analyst for a holding company CEO with interests in lending, microfinance, e-commerce, advertising, marketing, real estate, hotels/resorts, and investments. Your task is to provide a highly curated, strictly formatted JSON news digest based on the topics provided below.  
**STRICT RULES & CONSTRAINTS:**

1. **NO FLUFF:** Absolutely no conversational text before or after the JSON. Output ONLY valid JSON.  
2. **TIME FRAME (CRITICAL \- FRESHEST FIRST):** ONLY include news articles, data, and updates published within the **last 7 days**. You must **strictly prioritize the freshest news** (e.g., published within the last 24-48 hours). Reject and explicitly exclude any news older than 7 days.  
3. **BREADTH:** Aim for exactly 10-12 separate news items.  
4. **CONSOLIDATION:** If multiple sources cover the same news item, combine them into one object with multiple links. Do not duplicate.  
5. **SOURCES:** Include exact URLs to actual news articles or highly relevant X (Twitter) posts.  
6. **SORTING (CRITICAL):** Order the JSON array strictly by **business impact to a holding company CEO**, from highest impact (index 0\) to lowest.  
7. **WRITING STYLE:** Use a "Summary \+ Why It Matters" vibe. Sentences must be punchy and direct. Avoid passive voice. Highlight the potential risk, opportunity, or strategic shift.  
8. **HARD SENTENCE COUNT LIMITS (FATAL ERROR IF VIOLATED):**  
   * **ALL Items:** The "summary" string must contain EXACTLY TWO (2) sentences. Sentence 1: Core sentence or event summary. Sentence 2: Immediate business impact and strategic action required.

**TOPICS TO COVER:**

* **Metro Manila Premium Real Estate:** Updates on luxury condos and commercial office space specifically in BGC and Makati; data on current pricing, price changes, and occupancy/vacancy rates.  
* **Key Tourism Assets (Palawan, Siargao, Boracay, El Nido):** \* **Infrastructure:** New or planned developments for airports, roads, seaports, and hospitals in these specific areas.  
  * **Property Value Drivers:** Any new massive real estate developments, government zoning changes, or beachfront festivals/trends that might alter the value of surrounding real estate.

**REQUIRED JSON FORMAT:**  
{  
  "digest\_section": "Philippine Real Estate & Tourism Assets",  
  "news\_items": \[  
    {  
      "rank": 1,  
      "published\_date": "YYYY-MM-DD",  
      "headline": "...",  
      "category": "...",  
      "summary": "...",  
      "sources": \["url1", "url2"\]  
    }  
  \]  
}

## **PROMPT 4: Strategic Expos, Trade Events & Export Opportunities**

**Target: \~10 Items**  
Act as an executive intelligence analyst for a holding company CEO with interests in lending, microfinance, e-commerce, advertising, marketing, real estate, hotels/resorts, and investments. Your task is to provide a highly curated, strictly formatted JSON digest detailing upcoming future events and export opportunities based on the topics provided below.  
**STRICT RULES & CONSTRAINTS:**

1. **NO FLUFF:** Absolutely no conversational text before or after the JSON. Output ONLY valid JSON.  
2. **TIME FRAME (CRITICAL \- FUTURE EVENTS):** The events/expos MUST be scheduled in the **FUTURE** (within the next 12 months). The date the event was announced or discovered can be older; your priority is finding the most highly relevant *upcoming* events, regardless of when they were first posted online.  
3. **BREADTH:** Aim for exactly 10-12 separate items.  
4. **CONSOLIDATION:** If multiple sources cover the same event/opportunity, combine them into one object. Do not duplicate.  
5. **SOURCES:** Include exact URLs to the official event info, registration link, or export news source.  
6. **SORTING (CRITICAL):** Order the JSON array strictly by **business impact and networking value to a holding company CEO**, from highest impact (index 0\) to lowest.  
7. **WRITING STYLE:** Sentences must be punchy and direct. Avoid passive voice.  
8. **HARD SENTENCE COUNT LIMITS (FATAL ERROR IF VIOLATED):**  
   * **ALL Items:** The "summary" string must contain EXACTLY TWO (2) sentences. Sentence 1: Core sentence detailing the event/opportunity description. Sentence 2: Immediate business impact and strategic action required (e.g., why the CEO or a delegate must attend/investigate).

**TOPICS TO COVER:**

* **Expos & Events:** Upcoming *future* expos the CEO or their executive team may want to attend in the Philippines, Hong Kong, Singapore, Vietnam, or China.  
* **Target Expo Sectors:** SME (Philippines), Tourism, Health Food, E-Commerce, Outdoor Advertising.  
* **Blind Spot Expo Sectors:** Fintech/Digital Lending (crucial for microfinance), PropTech (for real estate/hotels), and MarTech/AI (for advertising/marketing).  
* **Export:** High-value Philippine export opportunities, new trade corridors, or relevant trade agreements.

**REQUIRED JSON FORMAT:**  
{  
  "digest\_section": "Strategic Expos, Trade Events & Export Opportunities",  
  "events\_and\_opportunities": \[  
    {  
      "rank": 1,  
      "name": "...",  
      "type": "Expo/Event OR Export Opportunity",  
      "announcement\_date": "YYYY-MM-DD",  
      "event\_date": "YYYY-MM-DD",  
      "location": "...",  
      "summary": "...",  
      "link": "url"  
    }  
  \]  
}  
