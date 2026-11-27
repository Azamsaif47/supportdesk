import tempfile
import unittest
from pathlib import Path
from app import create_app


class SupportDeskTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.app = create_app({'TESTING':True,'SECRET_KEY':'test-only-secret','DATABASE':str(Path(self.directory.name)/'test.db'),'DEMO_MODE':False})
        self.client = self.app.test_client()

    def tearDown(self):
        self.directory.cleanup()

    def write(self, client, path, data, method='post'):
        csrf=client.get('/api/session').json['csrf']
        return getattr(client,method)(path,json=data,headers={'X-CSRF-Token':csrf})

    def register(self, client=None, email='owner@example.com', invite=''):
        return self.write(client or self.client,'/api/register',{'name':'Workspace Owner','email':email,'password':'a-long-test-password','workspace':'Test Workspace','invite':invite})

    def make_ticket(self):
        self.register()
        customer=self.write(self.client,'/api/customers',{'name':'Elena Brooks','email':'elena@example.com','company':'Fieldwork'}).json['id']
        response=self.write(self.client,'/api/tickets',{'customer_id':customer,'subject':'Workspace access','message':'Please help with permissions.'})
        self.assertEqual(response.status_code,201)
        return response.json['id']

    def test_authentication_and_csrf(self):
        self.assertEqual(self.client.get('/api/data').status_code,401)
        self.assertEqual(self.client.post('/api/register',json={}).status_code,403)
        self.assertEqual(self.register().status_code,201)
        self.assertEqual(self.client.get('/api/session').json['user']['role'],'owner')
        self.write(self.client,'/api/logout',{})
        self.assertIsNone(self.client.get('/api/session').json['user'])
        self.assertEqual(self.write(self.client,'/api/login',{'email':'owner@example.com','password':'wrong'}).status_code,401)
        self.assertEqual(self.write(self.client,'/api/login',{'email':'owner@example.com','password':'a-long-test-password'}).status_code,200)

    def test_workspace_isolation(self):
        ticket=self.make_ticket()
        other=self.app.test_client()
        self.register(other,'other@example.com')
        self.assertEqual(other.get('/api/data').json['tickets'],[])
        self.assertEqual(other.get(f'/api/tickets/{ticket}').status_code,404)
        self.assertEqual(self.write(other,f'/api/tickets/{ticket}',{'status':'resolved'},'patch').status_code,404)
        self.assertEqual(self.write(other,f'/api/tickets/{ticket}/messages',{'body':'unauthorized'}).status_code,404)
        foreign_id=other.get('/api/session').json['user']['id']
        self.assertEqual(self.write(self.client,f'/api/tickets/{ticket}',{'assignee_id':foreign_id},'patch').status_code,400)

    def test_lifecycle_and_internal_note_privacy(self):
        ticket=self.make_ticket()
        detail=self.client.get(f'/api/tickets/{ticket}').json
        token=detail['ticket']['portal_token']
        self.write(self.client,f'/api/tickets/{ticket}/messages',{'body':'Private investigation','kind':'note'})
        self.write(self.client,f'/api/tickets/{ticket}/messages',{'body':'Here is the solution.','kind':'reply'})
        response=self.write(self.client,f'/api/tickets/{ticket}',{'status':'resolved'},'patch')
        self.assertEqual(response.status_code,200)
        self.assertIsNotNone(self.client.get(f'/api/tickets/{ticket}').json['ticket']['resolved_at'])
        visitor=self.app.test_client()
        visible=visitor.get(f'/api/portal/ticket/{token}').json
        self.assertEqual([m['kind'] for m in visible['messages']],['customer','reply'])
        self.assertNotIn('Private investigation',str(visible))
        self.assertEqual(self.write(visitor,f'/api/portal/ticket/{token}',{'body':'Another question'}).status_code,201)
        reopened=self.client.get(f'/api/tickets/{ticket}').json['ticket']
        self.assertEqual(reopened['status'],'open')
        self.assertIsNone(reopened['resolved_at'])

    def test_public_intake(self):
        self.register()
        key=self.client.get('/api/session').json['workspace']['portal_key']
        visitor=self.app.test_client()
        response=self.write(visitor,f'/api/portal/{key}',{'name':'Customer','email':'customer@example.com','company':'','subject':'New request','message':'Need a hand'})
        self.assertEqual(response.status_code,201)
        self.assertEqual(len(self.client.get('/api/data').json['tickets']),1)
        self.assertEqual(visitor.get('/api/data').status_code,401)
        self.assertEqual(visitor.get('/api/portal/ticket/not-a-token').status_code,404)

    def test_single_use_invite_and_owner_permissions(self):
        self.register()
        token=self.write(self.client,'/api/invites',{}).json['token']
        agent=self.app.test_client()
        self.assertEqual(self.register(agent,'agent@example.com',token).status_code,201)
        self.assertEqual(agent.get('/api/session').json['user']['role'],'agent')
        self.assertEqual(self.write(agent,'/api/invites',{}).status_code,403)
        self.assertEqual(self.write(agent,'/api/workspace',{'name':'Changed'},'patch').status_code,403)
        third=self.app.test_client()
        self.assertEqual(self.register(third,'third@example.com',token).status_code,400)

    def test_invalid_values_and_transaction_rollback(self):
        ticket=self.make_ticket()
        self.assertEqual(self.write(self.client,f'/api/tickets/{ticket}',{'priority':'urgent','status':'broken'},'patch').status_code,400)
        self.assertEqual(self.client.get(f'/api/tickets/{ticket}').json['ticket']['priority'],'normal')
        self.assertEqual(self.write(self.client,f'/api/tickets/{ticket}/messages',{'body':'  '}).status_code,400)
        self.assertEqual(self.write(self.client,f'/api/tickets/{ticket}',{'workspace_id':99},'patch').status_code,400)

    def test_rate_limit_and_demo_disabled(self):
        for _ in range(10):
            self.assertEqual(self.write(self.client,'/api/login',{'email':'nobody@example.com','password':'wrong'}).status_code,401)
        self.assertEqual(self.write(self.client,'/api/login',{'email':'nobody@example.com','password':'wrong'}).status_code,429)
        self.assertEqual(self.client.get('/demo').status_code,404)

    def test_security_headers_and_duplicate_registration(self):
        self.register()
        second=self.app.test_client()
        self.assertEqual(self.register(second).status_code,409)
        response=self.client.get('/')
        self.assertEqual(response.headers['X-Frame-Options'],'DENY')
        self.assertIn("default-src 'self'",response.headers['Content-Security-Policy'])
        self.assertEqual(response.headers['Cache-Control'],'no-store')


if __name__ == '__main__':
    unittest.main()
