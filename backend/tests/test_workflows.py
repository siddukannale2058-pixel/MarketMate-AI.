"""Local API workflow smoke tests. Run from backend: python -m unittest discover -s tests"""
import os, tempfile, unittest
os.environ['DATABASE_PATH'] = os.path.join(tempfile.gettempdir(), 'marketmate_ai_unittest.db')
try: os.remove(os.environ['DATABASE_PATH'])
except FileNotFoundError: pass
from fastapi.testclient import TestClient
from main import app

class MarketMateWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.client = TestClient(app)
    def test_complete_core_workflow(self):
        c=self.client
        self.assertEqual(c.get('/api/health').status_code,200)
        self.assertEqual(c.put('/api/business',json={'name':'Test Shop','target_customer':'Local families'}).status_code,200)
        p=c.post('/api/products',json={'name':'Test item','price':100,'cost_price':40}); self.assertEqual(p.status_code,200); pid=p.json()['id']
        camp=c.post('/api/campaigns',json={'name':'Test campaign','objective':'Increase local awareness','product_id':pid}); self.assertEqual(camp.status_code,200); cid=camp.json()['id']
        self.assertEqual(c.post('/api/customers',json={'name':'Repeat','purchase_count':3,'last_purchase_date':'2026-12-01'}).status_code,200)
        self.assertEqual(c.get('/api/segments').json()['total_customers'],1)
        self.assertEqual(c.get('/api/offers/recommendations').status_code,200)
        self.assertEqual(c.post('/api/offers',json={'name':'Test offer','value':5,'product_id':pid}).status_code,200)
        self.assertEqual(c.put(f'/api/campaigns/{cid}/metrics',json={'impressions':1000,'clicks':50,'conversions':5,'revenue':300,'spend':100}).status_code,200)
        a=c.get('/api/analytics').json()['totals']; self.assertEqual(a['ctr_percent'],5.0); self.assertEqual(a['roas'],3.0)
        self.assertEqual(c.get('/api/recommendations/improvements').status_code,200)
        self.assertEqual(c.post('/api/ai/generate-content',json={'product_name':'Test item'}).status_code,200)
        self.assertEqual(c.get('/api/business-model').status_code,200)
        self.assertEqual(c.get('/api/dashboard').status_code,200)
    def test_validation_rejects_invalid_discount(self):
        r=self.client.post('/api/offers',json={'name':'Bad discount','offer_type':'percentage','value':150})
        self.assertEqual(r.status_code,422)

if __name__=='__main__': unittest.main()
