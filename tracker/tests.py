from datetime import date, timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework.authtoken.models import Token
from .models import Tracker, TrackerSettings

class TrackerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        User=get_user_model()
        cls.admin=User.objects.create_superuser('admin',password='test-password-long')
        cls.alice=User.objects.create_user('alice',password='test-password-long',first_name='Alice')
        cls.bob=User.objects.create_user('bob',password='test-password-long')
        cls.today=timezone.localdate()
        cls.a=Tracker.objects.create(tracker_no='ST-001',department='IT',subject='Gateway issue',type_of_request='Bug',developer=cls.alice,status='Closed',owner='ops',created_date=cls.today)
        cls.b=Tracker.objects.create(tracker_no='ST-002',department='HR',subject='Workflow request',type_of_request='Enhancement',developer=cls.bob,status='Open',owner='ops',created_date=cls.today)
        cls.c=Tracker.objects.create(tracker_no='ST-003',department='IT',subject='Denied request',type_of_request='Request',developer=cls.alice,status='Rejected',owner='ops',created_date=date(2024,3,1))
    def api(self,user=None):
        c=APIClient()
        if user:c.force_authenticate(user=user)
        return c
    def record(self,no,**kwargs):
        return {'tracker_no':no,'department':'IT','subject':'New tracker','type_of_request':'Request','developer':'alice','owner':'ops',**kwargs}
    def bulk(self,mode,records,user=None):
        return self.api(user or self.admin).post(f'/api/v1/trackers/bulk/{mode}/',{'records':records},format='json')
    def test_authentication(self):
        self.assertEqual(self.api().get('/api/v1/trackers/').status_code,401)
        self.assertEqual(Client().get('/').status_code,302)
    def test_token_authentication(self):
        token=Token.objects.create(user=self.admin)
        c=APIClient()
        c.credentials(HTTP_AUTHORIZATION='Token '+token.key)
        self.assertEqual(c.get('/api/v1/trackers/').status_code,200)
        self.assertEqual(c.post('/api/v1/trackers/bulk/insert/',[self.record('ST-010')],format='json').status_code,201)
    def test_developer_write_permissions(self):
        c=self.api(self.alice)
        self.assertEqual(c.patch(f'/api/v1/trackers/{self.b.pk}/',{'status':'Closed'},format='json').status_code,403)
        self.assertEqual(c.patch(f'/api/v1/trackers/{self.a.pk}/',{'developer':'bob'},format='json').status_code,403)
        self.assertEqual(c.patch(f'/api/v1/trackers/{self.a.pk}/',{'status':'Open'},format='json').status_code,200)
        self.assertEqual(c.post('/api/v1/trackers/',self.record('ST-004'),format='json').status_code,201)
        self.assertEqual(c.post('/api/v1/trackers/',self.record('ST-005',developer='bob'),format='json').status_code,403)
        self.assertEqual(self.bulk('insert',[self.record('ST-006')],self.alice).status_code,403)
    def test_bulk_insert_and_conflict(self):
        r=self.bulk('insert',[self.record('ST-100'),self.record('ST-101',status='Closed')])
        self.assertEqual(r.status_code,201,r.data)
        self.assertEqual(r.data['inserted'],2)
        r=self.bulk('insert',[self.record('ST-102'),self.record('ST-100')])
        self.assertEqual(r.status_code,400)
        self.assertFalse(Tracker.objects.filter(tracker_no='ST-102').exists())
    def test_bulk_update_partial_and_rollback(self):
        r=self.bulk('update',[{'tracker_no':'ST-001','status':'Open'},{'tracker_no':'missing','status':'Rejected'}])
        self.assertEqual(r.status_code,400)
        self.a.refresh_from_db();self.assertEqual(self.a.status,'Closed')
        r=self.bulk('update',[{'tracker_no':'ST-001','prod_deployment_date':None,'status':'Open'}])
        self.assertEqual(r.status_code,200,r.data);self.a.refresh_from_db()
        self.assertEqual(self.a.status,'Open');self.assertEqual(self.a.subject,'Gateway issue')
    def test_upsert_and_idempotence(self):
        records=[{'tracker_no':'ST-001','subject':'Updated subject'},self.record('ST-110',status='Rejected')]
        r=self.bulk('upsert',records);self.assertEqual(r.status_code,200,r.data)
        self.assertEqual((r.data['inserted'],r.data['updated']),(1,1))
        again=self.bulk('upsert',records);self.assertEqual((again.data['inserted'],again.data['updated']),(0,2))
        self.assertEqual(Tracker.objects.filter(tracker_no='ST-110').count(),1)
    def test_bulk_validation_atomic(self):
        for bad in [self.record('BAD',status='Unknown'),self.record('BAD',developer='missing'),self.record('BAD',created_date='invalid'),self.record('BAD',unexpected='value')]:
            r=self.bulk('upsert',[self.record('GOOD'),bad])
            self.assertEqual(r.status_code,400,r.data)
            self.assertFalse(Tracker.objects.filter(tracker_no='GOOD').exists())
        r=self.bulk('upsert',[self.record('DUP'),self.record(' DUP ')])
        self.assertEqual(r.status_code,400);self.assertFalse(Tracker.objects.filter(tracker_no='DUP').exists())
    def test_required_and_immutable_tracker_no(self):
        c=self.api(self.admin)
        self.assertEqual(c.post('/api/v1/trackers/',self.record('ST-001'),format='json').status_code,400)
        self.assertEqual(c.patch(f'/api/v1/trackers/{self.a.pk}/',{'tracker_no':'NEW'},format='json').status_code,400)
    def test_dashboard_reports(self):
        r=self.api(self.alice).get('/api/v1/reports/dashboard/')
        self.assertEqual(r.status_code,200,r.data)
        d=r.data
        self.assertEqual(d['totals'],{'total':3,'open':1,'closed':1,'rejected':1})
        self.assertEqual(d['today'],{'total':2,'open':1,'closed':1,'rejected':0})
        self.assertEqual(sum(x['total'] for x in d['monthly']),3)
        self.assertEqual(sum(x['total'] for x in d['yearly']),3)
        self.assertEqual(sum(x['total'] for x in d['departments']),3)
        self.assertEqual(sum(x['total'] for x in d['developers']),3)
        filtered=self.api(self.alice).get('/api/v1/reports/dashboard/?year=2024&month=3')
        self.assertEqual(filtered.data['totals']['total'],1)
        self.assertEqual(filtered.data['today']['total'],2)
        self.assertEqual(self.api(self.admin).get('/api/v1/reports/dashboard/?month=13').status_code,400)
    def test_home_scope_and_fy(self):
        TrackerSettings.objects.filter(pk=1).update(fiscal_year_start_month=4)
        Tracker.objects.create(**{**self.record('ST-FY'), 'developer':self.alice,'created_date':date(2025,4,1)})
        Tracker.objects.create(**{**self.record('ST-BEFORE'), 'developer':self.alice,'created_date':date(2025,3,31)})
        Tracker.objects.create(**{**self.record('ST-FUTURE'), 'developer':self.alice,'created_date':date(2026,4,1)})
        with patch('tracker.reports.timezone.localdate',return_value=date(2025,12,1)):
            r=self.api(self.alice).get('/api/v1/reports/home/?year=2024')
        self.assertEqual(r.data['totals']['total'],1)
        expected=Tracker.objects.filter(developer=self.alice,created_date__gte=date(2025,4,1),created_date__lt=date(2026,4,1)).count()
        self.assertEqual(r.data['current_fy']['total'],expected)
        self.assertEqual(r.data['fy_start'],'2025-04-01')
        self.assertEqual(r.data['fy_end_exclusive'],'2026-04-01')
    def test_search_pagination_and_mine(self):
        Tracker.objects.bulk_create([Tracker(tracker_no=f'P-{i}',department='IT',subject='Pagination test',type_of_request='Bug',developer=self.alice,owner='ops') for i in range(110)])
        c=self.api(self.alice)
        r=c.get('/api/v1/trackers/?q=Pagination')
        self.assertEqual((r.data['count'],len(r.data['results'])),(110,100))
        self.assertEqual(r.data['results'][0]['tracker_no'],'P-109')
        self.assertEqual(len(c.get('/api/v1/trackers/?q=Pagination&page=2').data['results']),10)
        self.assertEqual(c.get('/api/v1/trackers/?q=Gateway').data['count'],1)
        self.assertEqual(c.get('/api/v1/trackers/?mine=1').data['count'],112)
        self.assertEqual(c.get(f'/api/v1/trackers/{self.a.pk}/').data['tracker_no'],'ST-001')
    def test_pages_and_settings(self):
        client=Client();client.force_login(self.alice)
        for url in ('/','/dashboard/','/trackers/','/password/'):
            self.assertEqual(client.get(url).status_code,200,url)
        self.assertEqual(client.get('/settings/').status_code,403)
        client.force_login(self.admin)
        self.assertEqual(client.get('/settings/').status_code,200)
        self.assertEqual(client.post('/settings/',{'fiscal_year_start_month':7}).status_code,302)
        self.assertEqual(TrackerSettings.current().fiscal_year_start_month,7)
        self.assertEqual(client.get('/health/').status_code,200)
    def test_description_bulk_and_search(self):
        detail = 'Intermittent production timeout.\nSecond line: investigate logs.'
        result = self.bulk('insert', [self.record('ST-DESC', description=detail)])
        self.assertEqual(result.status_code, 201, result.data)
        tracker = Tracker.objects.get(tracker_no='ST-DESC')
        self.assertEqual(tracker.description, detail)
        self.assertEqual(self.a.description, '')
        c = self.api(self.admin)
        response = c.get('/api/v1/trackers/?q=investigate%20logs')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['description'], detail)
        response = self.bulk('upsert', [{'tracker_no': 'ST-DESC', 'status': 'Closed'}])
        self.assertEqual(response.status_code, 200, response.data)
        tracker.refresh_from_db()
        self.assertEqual(tracker.description, detail)
        response = self.bulk('upsert', [{'tracker_no': 'ST-DESC', 'description': 'Revised'}])
        self.assertEqual(response.status_code, 200, response.data)
        tracker.refresh_from_db()
        self.assertEqual(tracker.description, 'Revised')
        response = self.bulk('update', [{'tracker_no': 'ST-DESC', 'description': ''}])
        self.assertEqual(response.status_code, 200, response.data)
        tracker.refresh_from_db()
        self.assertEqual(tracker.description, '')

    def test_description_single_record(self):
        c = self.api(self.alice)
        response = c.post('/api/v1/trackers/', self.record('ST-SINGLE', description='Initial detail'), format='json')
        self.assertEqual(response.status_code, 201, response.data)
        pk = response.data['id']
        response = c.patch(f'/api/v1/trackers/{pk}/', {'description': 'Updated detail'}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(response.data['description'], 'Updated detail')
        self.assertEqual(c.get(f'/api/v1/trackers/{pk}/').data['description'], 'Updated detail')
        self.assertEqual(c.patch(f'/api/v1/trackers/{pk}/', {'description': None}, format='json').status_code, 400)

    def test_workflow_statuses_and_reports(self):
        stages = ['In Progress', 'In UAT', 'Pending For Deployment', 'Under Discussion', 'On Hold']
        r = self.bulk('upsert', [self.record(f'ST-WF-{i}', status=stage, created_date=self.today.isoformat())
                                 for i, stage in enumerate(stages)])
        self.assertEqual(r.status_code, 200, r.data)
        c = self.api(self.admin)
        for i, stage in enumerate(stages):
            with self.subTest(stage=stage):
                r = c.get('/api/v1/trackers/', {'status': stage})
                self.assertEqual(r.status_code, 200, r.data)
                self.assertEqual(r.data['count'], 1)
                self.assertEqual(r.data['results'][0]['status'], stage)
                self.assertEqual(Tracker.objects.get(tracker_no=f'ST-WF-{i}').status, stage)
        r = c.get('/api/v1/reports/dashboard/')
        self.assertEqual(r.data['totals'], {'total': 8, 'open': 6, 'closed': 1, 'rejected': 1})
        self.assertEqual(r.data['today'], {'total': 7, 'open': 6, 'closed': 1, 'rejected': 0})
        for grouping in ('yearly', 'monthly', 'developers', 'departments'):
            self.assertEqual(sum(row['open'] for row in r.data[grouping]), 6)
            for row in r.data[grouping]:
                self.assertEqual(row['total'], row['open'] + row['closed'] + row['rejected'])
        home = self.api(self.alice).get('/api/v1/reports/home/')
        self.assertEqual(home.data['totals'], {'total': 7, 'open': 5, 'closed': 1, 'rejected': 1})
        self.assertEqual(home.data['current_fy']['open'], 5)
        client = Client()
        client.force_login(self.admin)
        page = client.get('/trackers/')
        for stage in stages:
            self.assertContains(page, f'<option value="{stage}">{stage}</option>', html=True)

    def test_workflow_status_transitions(self):
        c = self.api(self.alice)
        r = c.post('/api/v1/trackers/', self.record('ST-WORKFLOW', status='In Progress'), format='json')
        self.assertEqual(r.status_code, 201, r.data)
        url = f"/api/v1/trackers/{r.data['id']}/"
        for stage in ('In UAT', 'Pending For Deployment', 'Under Discussion', 'On Hold', 'Closed'):
            r = c.patch(url, {'status': stage}, format='json')
            self.assertEqual(r.status_code, 200, r.data)
            self.assertEqual(r.data['status'], stage)
        self.assertEqual(c.patch(url, {'status': 'Invalid stage'}, format='json').status_code, 400)

    def test_inline_bulk_update_permissions_and_atomicity(self):
        url = '/api/v1/trackers/inline-update/'
        c = self.api(self.alice)
        # Assigned developers can update several of their own records but cannot reassign.
        good = {'records': [{'tracker_no': 'ST-001', 'status': 'In Progress', 'estimated_hrs': '1.25'},
                            {'tracker_no': 'ST-003', 'approver_name': 'Technical Lead'}]}
        r = c.post(url, good, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['updated'], 2)
        self.a.refresh_from_db()
        self.c.refresh_from_db()
        self.assertEqual(str(self.a.estimated_hrs), '1.25')
        self.assertEqual(self.c.approver_name, 'Technical Lead')
        self.assertEqual(self.a.subject, 'Gateway issue')
        # An unauthorized row rejects the whole batch.
        r = c.post(url, {'records': [{'tracker_no': 'ST-001', 'status': 'Closed'},
                                    {'tracker_no': 'ST-002', 'subject': 'Unauthorized'}]}, format='json')
        self.assertEqual(r.status_code, 403, r.data)
        self.a.refresh_from_db()
        self.assertEqual(self.a.status, 'In Progress')
        r = c.post(url, {'records': [{'tracker_no': 'ST-001', 'developer': 'bob'}]}, format='json')
        self.assertEqual(r.status_code, 403, r.data)
        self.a.refresh_from_db()
        self.assertEqual(self.a.developer, self.alice)
        self.assertEqual(self.api().post(url, good, format='json').status_code, 401)
        # Integration bulk endpoints remain staff-only.
        self.assertEqual(self.bulk('update', [{'tracker_no': 'ST-001', 'status': 'Closed'}], self.alice).status_code, 403)
        admin = self.api(self.admin)
        r = admin.post(url, {'records': [{'tracker_no': 'ST-001', 'developer': 'bob'},
                                        {'tracker_no': 'ST-002', 'department': 'Finance'}]}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.a.refresh_from_db()
        self.b.refresh_from_db()
        self.assertEqual(self.a.developer, self.bob)
        self.assertEqual(self.b.department, 'Finance')

    def test_new_fields_and_filter_metadata(self):
        url = '/api/v1/trackers/'
        c = self.api(self.admin)
        r = self.bulk('upsert', [self.record('ST-HRS', approver_name='Project Approver', estimated_hrs='12.50')])
        self.assertEqual(r.status_code, 200, r.data)
        r = c.get(url, {'q': 'Project Approver', 'developer': 'alice', 'department': 'IT', 'status': 'Open'})
        self.assertEqual(r.data['count'], 1)
        self.assertEqual(r.data['results'][0]['estimated_hrs'], '12.50')
        self.assertEqual(r.data['results'][0]['approver_name'], 'Project Approver')
        self.assertEqual(c.get(url, {'department': 'HR', 'developer': 'alice'}).data['count'], 0)
        r = c.get('/api/v1/trackers/filters/')
        self.assertEqual(r.data['departments'], ['HR', 'IT'])
        self.assertEqual(self.api().get('/api/v1/trackers/filters/').status_code, 401)
        for value in ('-0.01', '1.234', '10000000', 'invalid'):
            r = self.bulk('update', [{'tracker_no': 'ST-001', 'status': 'Open'},
                                     {'tracker_no': 'ST-HRS', 'estimated_hrs': value}])
            self.assertEqual(r.status_code, 400, r.data)
            self.a.refresh_from_db()
            self.assertEqual(self.a.status, 'Closed')
        r = self.bulk('update', [{'tracker_no': 'ST-HRS', 'estimated_hrs': None, 'approver_name': ''}])
        self.assertEqual(r.status_code, 200, r.data)
        tracker = Tracker.objects.get(tracker_no='ST-HRS')
        self.assertIsNone(tracker.estimated_hrs)
        self.assertEqual(tracker.approver_name, '')
        self.assertIsNone(self.a.estimated_hrs)
        self.assertEqual(self.a.approver_name, '')
        client = Client()
        client.force_login(self.alice)
        page = client.get('/trackers/')
        for marker in ('developer-filter','department-filter','edit-list','save-inline','Approver name','Estimated Hrs'):
            self.assertContains(page, marker)

    def test_external_status_is_independent_and_editable(self):
        external = 'Customer Action awaited / external review'
        r = self.bulk('insert', [self.record('ST-EXTERNAL', external_status=external)])
        self.assertEqual(r.status_code, 201, r.data)
        tr = Tracker.objects.get(tracker_no='ST-EXTERNAL')
        self.assertEqual(tr.external_status, external)
        self.assertEqual(tr.status, 'Open')
        self.assertEqual(self.a.external_status, '')
        c = self.api(self.alice)
        results = c.get('/api/v1/trackers/', {'q': 'external review'})
        self.assertEqual(results.data['count'], 1)
        self.assertEqual(results.data['results'][0]['external_status'], external)
        r = c.post('/api/v1/trackers/inline-update/', {'records': [
            {'tracker_no': 'ST-EXTERNAL', 'external_status': 'UAT Awaited'},
            {'tracker_no': 'ST-001', 'external_status': 'Resolved externally'}]}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        tr.refresh_from_db()
        self.assertEqual(tr.external_status, 'UAT Awaited')
        self.assertEqual(tr.status, 'Open')
        r = self.bulk('upsert', [{'tracker_no': 'ST-EXTERNAL', 'status': 'In UAT'}])
        self.assertEqual(r.status_code, 200, r.data)
        tr.refresh_from_db()
        self.assertEqual(tr.external_status, 'UAT Awaited')
        self.assertEqual(tr.status, 'In UAT')
        r = c.patch(f'/api/v1/trackers/{tr.pk}/', {'external_status': ''}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['external_status'], '')
        self.assertEqual(r.data['status'], 'In UAT')
        client = Client()
        client.force_login(self.alice)
        self.assertContains(client.get('/trackers/'), '<th>External Status</th>', html=True)

    def test_home_in_progress_tickets_are_personal_and_current(self):
        Tracker.objects.bulk_create([
            Tracker(tracker_no=f'IP-{i:02d}', department='IT', subject=f'My work {i}',
                    type_of_request='Request', developer=self.alice,
                    status=Tracker.Status.IN_PROGRESS, owner='ops', created_date=date(2020, 1, 1),
                    estimated_hrs='2.50')
            for i in range(12)
        ])
        Tracker.objects.create(tracker_no='OTHER-IP', department='IT', subject='Other developer work',
                               type_of_request='Request', developer=self.bob,
                               status=Tracker.Status.IN_PROGRESS, owner='ops')
        Tracker.objects.create(tracker_no='MY-UAT', department='IT', subject='UAT work',
                               type_of_request='Request', developer=self.alice,
                               status=Tracker.Status.IN_UAT, owner='ops')
        client = Client()
        client.force_login(self.alice)
        r = client.get('/?year=2026&month=12')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context['in_progress_count'], 12)
        self.assertEqual([tr.tracker_no for tr in r.context['in_progress_tickets']],
                         [f'IP-{i:02d}' for i in range(11, 1, -1)])
        self.assertContains(r, 'In Progress Tickets')
        self.assertContains(r, 'Showing latest 10')
        self.assertContains(r, '2.50')
        self.assertContains(r, '?mine=1&amp;status=In%20Progress')
        self.assertNotContains(r, 'OTHER-IP')
        self.assertNotContains(r, 'MY-UAT')
        # View-all link is backed by the exact status and personal filters.
        results = self.api(self.alice).get('/api/v1/trackers/', {'mine': '1', 'status': 'In Progress'})
        self.assertEqual(results.data['count'], 12)
        client.force_login(self.admin)
        empty = client.get('/')
        self.assertEqual(empty.context['in_progress_count'], 0)
        self.assertContains(empty, 'No in-progress tickets assigned to you.')

    def test_session_csrf(self):
        c=Client(enforce_csrf_checks=True)
        c.force_login(self.alice)
        self.assertEqual(c.patch(f'/api/v1/trackers/{self.a.pk}/',{'status':'Open'},content_type='application/json').status_code,403)
        c.get('/trackers/')
        csrf=c.cookies['csrftoken'].value
        self.assertEqual(c.patch(f'/api/v1/trackers/{self.a.pk}/',{'status':'Open'},content_type='application/json',HTTP_X_CSRFTOKEN=csrf).status_code,200)
