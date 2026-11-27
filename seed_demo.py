"""Create an explicitly labelled local demo workspace. Never runs automatically."""
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from werkzeug.security import generate_password_hash
from app import app


def seed():
    database = sqlite3.connect(app.config['DATABASE'])
    database.execute('PRAGMA foreign_keys=ON')
    if database.execute("SELECT 1 FROM users WHERE email='maya@demo.supportdesk.local'").fetchone():
        print('Demo workspace already exists; no data changed.')
        return
    timestamp = datetime.now(timezone.utc)
    stamp = lambda hours: (timestamp - timedelta(hours=hours)).isoformat()
    with database:
        workspace = database.execute('INSERT INTO workspaces(name,portal_key) VALUES (?,?)',
                                     ('Northstar · Demo', secrets.token_urlsafe(24))).lastrowid
        agents = []
        for name, email, role in [('Maya Chen','maya@demo.supportdesk.local','owner'),('Alex Rivera','alex@demo.supportdesk.local','agent'),('Sam Taylor','sam@demo.supportdesk.local','agent')]:
            agents.append(database.execute('INSERT INTO users(workspace_id,name,email,password,role) VALUES (?,?,?,?,?)',
                                          (workspace,name,email,generate_password_hash(secrets.token_urlsafe(32)),role)).lastrowid)
        samples = [
            ('Elena Brooks','elena@example.com','Fieldwork Studio','Team members can’t access the new workspace','urgent','open',0,3,'Hi team, we moved our design team into a new workspace this morning, but two members are seeing an access error. They accepted their invitations yesterday. Could you help us get them back in before our review at 4?'),
            ('Marcus Lee','marcus@example.com','Lumen Design','Can we export projects with their attachments?','normal','open',1,6,'We’re archiving our spring projects. Is there a way to export the project notes and attachments together? We have about twelve projects to archive.'),
            ('Priya Shah','priya@example.com','Orbit Labs','Invoice address needs updating','high','open',None,22,'Our billing address has changed. Can you update the address on our most recent invoice? The legal company name is staying the same.'),
            ('Oliver Grant','oliver@example.com','Common Ground','A question about guest permissions','normal','open',2,29,'We’d like to give a contractor access to one project without showing our other work. Which role should we use?'),
            ('Sofia Mendes','sofia@example.com','Forma','Webhook events arriving twice','high','open',1,48,'Our integration is receiving duplicate events for a few updates. We’re deduplicating using the event ID, but wanted to check whether there is a retry policy.'),
            ('James Wilson','james@example.com','Trailhead','Change the email on my account','low','open',None,68,'I’m moving to a new work email next week. How can I keep my existing project access when I change it?'),
            ('Nora Kim','nora@example.com','Hearth','Confirming our workspace migration','normal','pending',0,79,'Thanks for helping us migrate. We’re checking the last few project links with our team and will get back to you.'),
            ('Amir Hassan','amir@example.com','Folklore','API limit for a one-time import','normal','pending',2,97,'We’re preparing a one-time import of around 4,000 records. Could you recommend the best batching approach?'),
            ('Grace Park','grace@example.com','Aperture','Missing invitation email','normal','resolved',1,116,'My colleague hasn’t received their invitation. We checked spam and the address is correct.'),
            ('Daniel Reed','daniel@example.com','Gather','How to transfer project ownership','low','resolved',0,137,'I’m handing a project over to our operations lead. Where can I transfer ownership?'),
        ]
        for i,(name,email,company,subject,priority,status,agent,hours,message) in enumerate(samples):
            customer=database.execute('INSERT INTO customers(workspace_id,name,email,company) VALUES (?,?,?,?)',(workspace,name,email,company)).lastrowid
            ticket=database.execute('INSERT INTO tickets(workspace_id,customer_id,subject,status,priority,assignee_id,portal_token,created_at,updated_at,resolved_at) VALUES (?,?,?,?,?,?,?,?,?,?)',
                                    (workspace,customer,subject,status,priority,agents[agent] if agent is not None else None,secrets.token_urlsafe(32),stamp(hours),stamp(hours-.2),stamp(hours-2) if status=='resolved' else None)).lastrowid
            database.execute('INSERT INTO messages(ticket_id,author,kind,body,created_at) VALUES (?,?,?,?,?)',(ticket,name,'customer',message,stamp(hours)))
            if i==0:
                database.execute('INSERT INTO messages(ticket_id,author,kind,body,created_at) VALUES (?,?,?,?,?)',(ticket,'Maya Chen','reply','Hi Elena, thanks for the details. I’m checking the workspace roles now. Can you confirm whether both members are signing in with the same email addresses used in their invitations?',stamp(2.8)))
                database.execute('INSERT INTO messages(ticket_id,author,kind,body,created_at) VALUES (?,?,?,?,?)',(ticket,'Maya Chen','note','Check whether the previous workspace’s SSO policy is still attached to these two accounts before changing roles.',stamp(2.7)))
    database.close()
    print('Created Northstar · Demo with 3 agents, 10 customers, and 10 tickets.')
    print('To preview only: DEMO_MODE=1 .venv/bin/python app.py, then open http://127.0.0.1:5057/demo')


if __name__ == '__main__':
    seed()
