"""MarketMate AI: evidence-aware marketing assistant for small businesses.
Prototype analytics are based only on records entered by the business; no social APIs are implied.
"""
from __future__ import annotations
import json, os, sqlite3
from datetime import datetime, timezone, date, timedelta
from pathlib import Path
from typing import Optional
import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, ConfigDict

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / '.env')
DB = Path(os.getenv('DATABASE_PATH', str(BASE / 'marketmate.db')))
app = FastAPI(title='MarketMate AI API', version='1.0.0', description='Small-business marketing planning, customer segmentation and manual campaign analytics.')
origins = [x.strip() for x in os.getenv('FRONTEND_ORIGINS','http://localhost:5173,http://127.0.0.1:5173').split(',') if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=['*'], allow_headers=['*'])

def db():
    con=sqlite3.connect(DB, timeout=15); con.row_factory=sqlite3.Row; con.execute('PRAGMA foreign_keys=ON'); return con

def columns(con, table): return {r['name'] for r in con.execute(f'PRAGMA table_info({table})')}
def init_db():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS business(id INTEGER PRIMARY KEY CHECK(id=1),name TEXT NOT NULL DEFAULT '',category TEXT NOT NULL DEFAULT '',location TEXT NOT NULL DEFAULT '',description TEXT NOT NULL DEFAULT '',language TEXT NOT NULL DEFAULT 'English',target_customer TEXT NOT NULL DEFAULT '',marketing_goal TEXT NOT NULL DEFAULT 'Increase local awareness');
        INSERT OR IGNORE INTO business(id) VALUES(1);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,description TEXT NOT NULL DEFAULT '',price REAL NOT NULL CHECK(price>=0),cost_price REAL NOT NULL DEFAULT 0 CHECK(cost_price>=0),created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS campaigns(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,objective TEXT NOT NULL,channel TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'Planned',product_id INTEGER, audience TEXT NOT NULL DEFAULT '',budget REAL NOT NULL DEFAULT 0, start_date TEXT, end_date TEXT, created_at TEXT NOT NULL, FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE SET NULL);
        CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,phone_or_email TEXT NOT NULL DEFAULT '',city TEXT NOT NULL DEFAULT '',source TEXT NOT NULL DEFAULT 'Manual',purchase_count INTEGER NOT NULL DEFAULT 0 CHECK(purchase_count>=0),total_spend REAL NOT NULL DEFAULT 0 CHECK(total_spend>=0),last_purchase_date TEXT,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS offers(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,offer_type TEXT NOT NULL,value REAL NOT NULL CHECK(value>=0),min_order REAL NOT NULL DEFAULT 0,product_id INTEGER,reason TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'Suggested',created_at TEXT NOT NULL,FOREIGN KEY(product_id) REFERENCES products(id) ON DELETE SET NULL);
        CREATE TABLE IF NOT EXISTS metrics(id INTEGER PRIMARY KEY AUTOINCREMENT,campaign_id INTEGER NOT NULL UNIQUE,impressions INTEGER NOT NULL DEFAULT 0,reach INTEGER NOT NULL DEFAULT 0,clicks INTEGER NOT NULL DEFAULT 0,leads INTEGER NOT NULL DEFAULT 0,conversions INTEGER NOT NULL DEFAULT 0,revenue REAL NOT NULL DEFAULT 0,spend REAL NOT NULL DEFAULT 0,updated_at TEXT NOT NULL,FOREIGN KEY(campaign_id) REFERENCES campaigns(id) ON DELETE CASCADE);
        ''')
        # Safe additive migrations for an earlier starter database.
        for table, defs in {
          'business':[('target_customer',"TEXT NOT NULL DEFAULT ''"),('marketing_goal',"TEXT NOT NULL DEFAULT 'Increase local awareness'")],
          'products':[('cost_price','REAL NOT NULL DEFAULT 0')],
          'campaigns':[('product_id','INTEGER'),('audience',"TEXT NOT NULL DEFAULT ''"),('budget','REAL NOT NULL DEFAULT 0'),('start_date','TEXT'),('end_date','TEXT')]
        }.items():
            existing=columns(c,table)
            for name,decl in defs:
                if name not in existing: c.execute(f'ALTER TABLE {table} ADD COLUMN {name} {decl}')
init_db()

def now(): return datetime.now(timezone.utc).isoformat()
def rows(sql,args=()):
    with db() as c: return [dict(r) for r in c.execute(sql,args).fetchall()]
def row(sql,args=()):
    with db() as c:
        r=c.execute(sql,args).fetchone(); return dict(r) if r else None

class BusinessIn(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    name:str=Field(min_length=1,max_length=120); category:str=''; location:str=''; description:str=''; language:str='English'; target_customer:str=''; marketing_goal:str='Increase local awareness'
class ProductIn(BaseModel):
    name:str=Field(min_length=1,max_length=120); description:str=''; price:float=Field(ge=0); cost_price:float=Field(default=0,ge=0)
class CampaignIn(BaseModel):
    name:str=Field(min_length=1,max_length=120); objective:str=Field(min_length=1,max_length=250); channel:str='Instagram'; product_id:Optional[int]=None; audience:str=''; budget:float=Field(default=0,ge=0); start_date:Optional[str]=None; end_date:Optional[str]=None
class CustomerIn(BaseModel):
    name:str=Field(min_length=1,max_length=120); phone_or_email:str=''; city:str=''; source:str='Manual'; purchase_count:int=Field(default=0,ge=0); total_spend:float=Field(default=0,ge=0); last_purchase_date:Optional[str]=None
class MetricsIn(BaseModel):
    impressions:int=Field(default=0,ge=0); reach:int=Field(default=0,ge=0); clicks:int=Field(default=0,ge=0); leads:int=Field(default=0,ge=0); conversions:int=Field(default=0,ge=0); revenue:float=Field(default=0,ge=0); spend:float=Field(default=0,ge=0)
class OfferIn(BaseModel):
    name:str=Field(min_length=1,max_length=120); offer_type:str='percentage'; value:float=Field(ge=0); min_order:float=Field(default=0,ge=0); product_id:Optional[int]=None; reason:str=''
class GenerateIn(BaseModel):
    product_name:str=Field(min_length=1,max_length=120); product_description:str=''; audience:str='local customers'; platform:str='Instagram'; tone:str='Friendly'; language:str='English'; offer:str=''

@app.get('/api/health')
def health():
    try:
        with db() as c: c.execute('SELECT 1')
        return {'status':'healthy','project':'MarketMate AI','version':'1.0.0','database':'connected'}
    except Exception as e: raise HTTPException(503,'Database unavailable')
@app.get('/api/business')
def get_business(): return row('SELECT * FROM business WHERE id=1')
@app.put('/api/business')
def save_business(x:BusinessIn):
    with db() as c: c.execute('UPDATE business SET name=?,category=?,location=?,description=?,language=?,target_customer=?,marketing_goal=? WHERE id=1',(x.name,x.category,x.location,x.description,x.language,x.target_customer,x.marketing_goal))
    return get_business()
@app.get('/api/products')
def get_products(): return rows('SELECT * FROM products ORDER BY id DESC')
@app.post('/api/products')
def add_product(x:ProductIn):
    if x.cost_price>x.price: raise HTTPException(422,'Cost price cannot exceed selling price in this simple margin model.')
    with db() as c: cur=c.execute('INSERT INTO products(name,description,price,cost_price,created_at) VALUES(?,?,?,?,?)',(x.name,x.description,x.price,x.cost_price,now())); pid=cur.lastrowid
    return row('SELECT * FROM products WHERE id=?',(pid,))
@app.get('/api/campaigns')
def get_campaigns(): return rows('SELECT ca.*,p.name product_name FROM campaigns ca LEFT JOIN products p ON p.id=ca.product_id ORDER BY ca.id DESC')
@app.post('/api/campaigns')
def add_campaign(x:CampaignIn):
    if x.product_id and not row('SELECT id FROM products WHERE id=?',(x.product_id,)): raise HTTPException(404,'Selected product was not found.')
    if x.start_date and x.end_date and x.end_date<x.start_date: raise HTTPException(422,'End date must be on or after start date.')
    with db() as c: cur=c.execute('INSERT INTO campaigns(name,objective,channel,product_id,audience,budget,start_date,end_date,created_at) VALUES(?,?,?,?,?,?,?,?,?)',(x.name,x.objective,x.channel,x.product_id,x.audience,x.budget,x.start_date,x.end_date,now())); cid=cur.lastrowid
    return row('SELECT * FROM campaigns WHERE id=?',(cid,))
@app.get('/api/customers')
def get_customers(): return rows('SELECT * FROM customers ORDER BY id DESC')
@app.post('/api/customers')
def add_customer(x:CustomerIn):
    if x.last_purchase_date:
        try: date.fromisoformat(x.last_purchase_date)
        except ValueError: raise HTTPException(422,'last_purchase_date must use YYYY-MM-DD.')
    with db() as c: cur=c.execute('INSERT INTO customers(name,phone_or_email,city,source,purchase_count,total_spend,last_purchase_date,created_at) VALUES(?,?,?,?,?,?,?,?)',(x.name,x.phone_or_email,x.city,x.source,x.purchase_count,x.total_spend,x.last_purchase_date,now())); cid=cur.lastrowid
    return row('SELECT * FROM customers WHERE id=?',(cid,))
@app.get('/api/segments')
def segments():
    cs=rows('SELECT * FROM customers')
    today=date.today(); groups={'New customers':[],'Repeat customers':[],'At-risk / inactive':[],'Prospects / no purchase':[]}
    for x in cs:
        last=None
        if x['last_purchase_date']:
            try:last=date.fromisoformat(x['last_purchase_date'])
            except ValueError: pass
        if x['purchase_count']==0: key='Prospects / no purchase'
        elif x['purchase_count']>=2 and last and (today-last).days<=90: key='Repeat customers'
        elif last and (today-last).days>90: key='At-risk / inactive'
        else: key='New customers'
        groups[key].append(x)
    return {'basis':'Customer records entered by the business; rules are transparent and not predictive.','total_customers':len(cs),'segments':[{'name':k,'count':len(v),'customers':v,'suggestion':{'New customers':'Welcome offer and product education','Repeat customers':'Loyalty reward or referral request','At-risk / inactive':'Win-back message; test a modest incentive','Prospects / no purchase':'Answer questions and reduce purchase friction'}[k]} for k,v in groups.items()]}
@app.get('/api/offers')
def get_offers(): return rows('SELECT o.*,p.name product_name FROM offers o LEFT JOIN products p ON p.id=o.product_id ORDER BY o.id DESC')
@app.post('/api/offers')
def add_offer(x:OfferIn):
    if x.offer_type not in ('percentage','fixed'): raise HTTPException(422,'offer_type must be percentage or fixed.')
    if x.offer_type=='percentage' and x.value>100: raise HTTPException(422,'Percentage discount cannot exceed 100.')
    if x.product_id and not row('SELECT id FROM products WHERE id=?',(x.product_id,)): raise HTTPException(404,'Selected product was not found.')
    with db() as c: cur=c.execute('INSERT INTO offers(name,offer_type,value,min_order,product_id,reason,created_at) VALUES(?,?,?,?,?,?,?)',(x.name,x.offer_type,x.value,x.min_order,x.product_id,x.reason,now())); oid=cur.lastrowid
    return row('SELECT * FROM offers WHERE id=?',(oid,))
@app.get('/api/offers/recommendations')
def offer_recommendations():
    out=[]
    for p in rows('SELECT * FROM products'):
        margin=p['price']-p['cost_price']; pct=(margin/p['price']*100) if p['price'] else 0
        # Conservative suggested test capped to 20% of gross margin; never claims optimality.
        if p['price']>0 and margin>0:
            safe=min(10.0, round(pct*0.2,1))
            out.append({'product_id':p['id'],'product_name':p['name'],'offer_type':'percentage','suggested_value':safe,'gross_margin_percent':round(pct,1),'reason':f'Illustrative test capped at 20% of recorded gross margin ({pct:.1f}%). Validate costs, taxes and local rules before use.'})
        else: out.append({'product_id':p['id'],'product_name':p['name'],'offer_type':'none','suggested_value':0,'gross_margin_percent':round(pct,1),'reason':'No discount suggested: add accurate cost and selling prices with positive gross margin first.'})
    return {'recommendations':out,'disclaimer':'Heuristic suggestions, not financial forecasts. Check full costs and applicable consumer/advertising rules.'}
@app.put('/api/campaigns/{cid}/metrics')
def save_metrics(cid:int,x:MetricsIn):
    if not row('SELECT id FROM campaigns WHERE id=?',(cid,)): raise HTTPException(404,'Campaign not found.')
    with db() as c: c.execute('INSERT INTO metrics(campaign_id,impressions,reach,clicks,leads,conversions,revenue,spend,updated_at) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(campaign_id) DO UPDATE SET impressions=excluded.impressions,reach=excluded.reach,clicks=excluded.clicks,leads=excluded.leads,conversions=excluded.conversions,revenue=excluded.revenue,spend=excluded.spend,updated_at=excluded.updated_at',(cid,x.impressions,x.reach,x.clicks,x.leads,x.conversions,x.revenue,x.spend,now()))
    return row('SELECT * FROM metrics WHERE campaign_id=?',(cid,))
def enrich_metric(r):
    r=dict(r); imp=r['impressions']; spend=r['spend']; conv=r['conversions']; clicks=r['clicks']; r['ctr_percent']=round(clicks/imp*100,2) if imp else None; r['conversion_rate_percent']=round(conv/clicks*100,2) if clicks else None; r['roas']=round(r['revenue']/spend,2) if spend else None; return r
@app.get('/api/analytics')
def analytics():
    data=[enrich_metric(x) for x in rows('SELECT m.*,c.name campaign_name,c.channel,c.objective FROM metrics m JOIN campaigns c ON c.id=m.campaign_id ORDER BY m.id DESC')]
    totals={k:sum(x[k] for x in data) for k in ['impressions','reach','clicks','leads','conversions','revenue','spend']}
    totals['ctr_percent']=round(totals['clicks']/totals['impressions']*100,2) if totals['impressions'] else None
    totals['conversion_rate_percent']=round(totals['conversions']/totals['clicks']*100,2) if totals['clicks'] else None
    totals['roas']=round(totals['revenue']/totals['spend'],2) if totals['spend'] else None
    return {'source':'Manually entered campaign metrics','live_platform_data':False,'campaigns':data,'totals':totals,'note':'No social platform is connected. Empty metrics mean data has not been entered, not zero performance.'}
@app.get('/api/recommendations/campaigns')
def campaign_recommendations():
    biz=get_business(); products=get_products(); audience=biz.get('target_customer') or 'nearby customers'; goal=biz.get('marketing_goal') or 'Increase local awareness'
    ideas=[]
    for p in products[:8]:
        ideas.append({'name':f'{p["name"]} local spotlight','objective':goal,'channel':'Instagram','product_id':p['id'],'audience':audience,'reason':f'Promote {p["name"]} using its saved description and your stated target customer. Add verified details and a clear CTA.'})
        ideas.append({'name':f'{p["name"]} WhatsApp enquiry drive','objective':'Generate enquiries','channel':'WhatsApp','product_id':p['id'],'audience':audience,'reason':'Use a concise product message and invite customers to ask questions; send only to opted-in contacts.'})
    return {'recommendations':ideas,'basis':'Rule-based ideas from your saved business profile and products. They are planning suggestions, not measured predictions.'}
@app.get('/api/recommendations/improvements')
def improvement_recommendations():
    data=analytics()['campaigns']; out=[]
    if not data: out.append({'title':'Record campaign results','detail':'Enter impressions, clicks, leads, conversions, revenue and spend for a campaign. No performance judgement is possible until metrics exist.'})
    for m in data:
        if m['ctr_percent'] is not None and m['ctr_percent']<1: out.append({'title':f'Review creative for {m["campaign_name"]}','detail':f'Recorded CTR is {m["ctr_percent"]}%. Test a clearer first line, stronger visual and more specific audience; compare the next run.'})
        if m['conversion_rate_percent'] is not None and m['conversion_rate_percent']<2: out.append({'title':f'Check the conversion path for {m["campaign_name"]}','detail':f'Recorded click-to-conversion rate is {m["conversion_rate_percent"]}%. Review landing page, response time, price clarity and CTA.'})
        if m['roas'] is not None and m['roas']<1: out.append({'title':f'Review spend for {m["campaign_name"]}','detail':f'Recorded ROAS is {m["roas"]}x. Revenue is below recorded ad spend; review audience, offer and budget before increasing spend.'})
        if m['ctr_percent'] is not None and m['ctr_percent']>=1 and (m['conversion_rate_percent'] is None or m['conversion_rate_percent']>=2): out.append({'title':f'Keep testing {m["campaign_name"]}','detail':'Recorded engagement/conversion indicators do not trigger the simple low-performance checks. Run a controlled creative or audience test; this is not proof of success.'})
    return {'recommendations':out,'basis':'Transparent heuristic rules applied to manually entered campaign metrics; thresholds are indicative, not universal benchmarks.'}
@app.post('/api/ai/generate-content')
async def generate_content(x: GenerateIn):
    key = os.getenv('GEMINI_API_KEY', '').strip()
    model = os.getenv('GEMINI_MODEL', 'gemini-2.0-flash')

    prompt = f'''Create a useful small-business marketing draft. Do not invent product features, prices, reviews, guarantees, stock, certifications or results. Clearly use only supplied facts. Return JSON keys headline,caption,call_to_action,hashtags (array). Language: {x.language}; platform: {x.platform}; tone: {x.tone}; product: {x.product_name}; details: {x.product_description}; audience: {x.audience}; offer: {x.offer or 'none'}.'''

    if key:
        try:
            async with httpx.AsyncClient(timeout=35) as client:
                r = await client.post(
                    f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                    params={'key': key},
                    json={
                        'contents': [{'parts': [{'text': prompt}]}],
                        'generationConfig': {'responseMimeType': 'application/json'}
                    }
                )

            r.raise_for_status()
            txt = r.json()['candidates'][0]['content']['parts'][0]['text']
            result = json.loads(txt)

            required = {'headline', 'caption', 'call_to_action', 'hashtags'}
            if not required.issubset(result) or not isinstance(result['hashtags'], list):
                raise ValueError('Unexpected AI response schema')

            return {
                'mode': 'gemini',
                'notice': 'AI-generated draft. Review factual claims and terms before publishing.',
                'platform': x.platform,
                'language': x.language,
                **{k: result[k] for k in required}
            }

        except httpx.HTTPStatusError as e:
            print("GEMINI HTTP STATUS:", e.response.status_code)
            print("GEMINI ERROR DETAILS:", e.response.text[:1500])
            raise HTTPException(502, "AI provider request failed. Check backend logs.")

        except Exception as e:
            print("GEMINI ERROR TYPE:", type(e).__name__)
            raise HTTPException(502, "AI content generation failed. Check backend logs.")

    desc = f' — {x.product_description}' if x.product_description else ''
    return {
        'mode': 'template',
        'notice': 'Template-based draft, not an AI model response. Add GEMINI_API_KEY to enable Gemini. Edit and verify before publishing.',
        'platform': x.platform,
        'language': x.language,
        'headline': f'Discover {x.product_name}',
        'caption': f'Meet {x.product_name}{desc}. Made for {x.audience}. {x.offer} Ask us for details.',
        'call_to_action': 'Message us to learn more.',
        'hashtags': ['#ShopLocal', '#SmallBusiness', '#DiscoverLocal']
    }
@app.get('/api/dashboard')
def dashboard():
    b=get_business(); ps=get_products(); cs=get_campaigns(); cu=get_customers(); an=analytics()['totals']
    return {'business_name':b['name'],'products':len(ps),'campaigns':len(cs),'planned_campaigns':sum(c['status']=='Planned' for c in cs),'customers':len(cu),'offers':len(get_offers()),'analytics':an,'analytics_status':'Manual metrics; no live social integration'}
@app.get('/api/business-model')
def business_model():
    return {'target_customers':['Local retail shops and kirana stores','Cafés and restaurants','Home-based sellers and micro-businesses','Beauty, wellness and professional service providers'],'revenue_model':['Freemium: limited monthly content and campaign plans','Subscription tiers for higher usage, saved templates and team seats','Optional paid onboarding/training for local business associations'],'benefits':['Reduces the time and expertise needed to plan basic marketing','Keeps business facts and products in one workspace','Makes customer groups and campaign metrics understandable','Offers transparent suggestions without pretending to connect platforms'],'competitors':[{'name':'Canva','strength':'Design and creative templates','positioning':'MarketMate focuses on the marketing workflow and business context, not replacing design tools.'},{'name':'Buffer / Hootsuite','strength':'Social scheduling and channel management','positioning':'MarketMate prototype focuses on planning and small-business guidance; publishing integrations are future work.'},{'name':'Mailchimp','strength':'Email marketing and automation','positioning':'MarketMate adds a lightweight local-business campaign and customer view; not an email automation replacement.'}],'expansion':['Start with one-business workspaces and local pilot feedback','Add multilingual templates and industry playbooks','Add consent-based imports and approved social integrations','Introduce multi-location, team roles and subscription billing'],'disclaimer':'Competitor descriptions are high-level positioning, not a current feature or pricing audit.'}
