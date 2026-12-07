# Demo script and limitations

## Suggested 5-minute demo

1. Create a business profile with target customer and a measurable marketing goal.
2. Add a product with selling price and unit cost.
3. Generate a caption. Show whether it is Gemini-generated or template fallback; review factual accuracy.
4. Open campaign planner, refresh ideas and save one campaign.
5. Add a few synthetic customer records with purchase counts and last-purchase dates. Explain the transparent segment rules.
6. Review offer suggestions and explain that margin/cost assumptions must be validated.
7. Enter sample campaign metrics clearly labelled as simulated demo data. Show calculated CTR, conversion rate and ROAS, then inspect improvement prompts.
8. Show the business plan page.

## Data integrity

Use only permissioned customer information. For a public hackathon presentation, use synthetic customer data and clearly label any sample campaign performance as simulated. Never imply the sample metrics are actual client outcomes.

## Current limitations

- No login, authentication, authorisation, or multi-tenant data separation.
- No live social network integrations, publishing, ad account access or automatic attribution.
- No customer import/export or consent-management workflow yet.
- Segmentation uses explicit deterministic rules; it does not predict lifetime value or churn.
- Campaign and offer suggestions are heuristic, not trained or experimentally validated.
- Gemini availability depends on API key, model availability, quotas and network. Without a key the app returns a labelled template.
- The prototype should remain local or behind appropriate security controls. Do not deploy publicly with real personal/customer data.
