from django.contrib.auth import get_user_model
from django.db import transaction, IntegrityError
from django.db.models import Q
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Tracker, TrackerSettings
from .serializers import TrackerSerializer
from .reports import dashboard_report, home_report, period_filter
from .pagination import RecentPagination

WRITE_FIELDS = {'tracker_no','department','subject','description','type_of_request','developer','status','external_status','expected_prod_deployment_date',
                'prod_deployment_date','business_approval_date','release_pull_request','created_date','owner','approver_name','estimated_hrs'}

def lock_writes():
    TrackerSettings.current()
    TrackerSettings.objects.select_for_update().get(pk=1)

def check_fields(data):
    extra = set(data) - WRITE_FIELDS
    if extra:
        raise ValidationError({'fields':f"Unknown or read-only fields: {', '.join(sorted(extra))}"})

def conflict():
    return Response({'detail':'A conflicting tracker write occurred. No changes were committed. Refresh and retry.'},status=409)

class TrackerList(generics.ListCreateAPIView):
    serializer_class = TrackerSerializer
    pagination_class = RecentPagination
    def get_queryset(self):
        qs=Tracker.objects.select_related('developer')
        if self.request.query_params.get('mine')=='1':
            qs=qs.filter(developer=self.request.user)
        q=self.request.query_params.get('q','').strip()
        if q:
            qs=qs.filter(Q(tracker_no__icontains=q)|Q(subject__icontains=q)|Q(description__icontains=q)|Q(department__icontains=q)|
                         Q(type_of_request__icontains=q)|Q(external_status__icontains=q)|Q(developer__username__icontains=q)|
                         Q(developer__first_name__icontains=q)|Q(developer__last_name__icontains=q)|
                         Q(owner__icontains=q)|Q(approver_name__icontains=q)|Q(release_pull_request__icontains=q))
        for field in ('status','department','developer'):
            value=self.request.query_params.get(field)
            if value:
                qs=qs.filter(**{('developer__username' if field=='developer' else field):value})
        try:
            qs,_,_=period_filter(qs,self.request.query_params)
        except (ValueError,TypeError) as exc:
            raise ValidationError({'period':str(exc)})
        return qs
    def create(self,request,*args,**kwargs):
        if not isinstance(request.data,dict):
            raise ValidationError('Send one tracker object.')
        check_fields(request.data)
        serializer=self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if not request.user.is_staff and serializer.validated_data['developer'] != request.user:
            raise PermissionDenied('Developers can create trackers assigned to themselves only.')
        try:
            with transaction.atomic():
                lock_writes()
                if Tracker.objects.filter(tracker_no=serializer.validated_data['tracker_no']).exists():
                    raise ValidationError({'tracker_no':'Tracker number already exists.'})
                serializer.save()
        except IntegrityError:
            return conflict()
        return Response(serializer.data,status=201)

class TrackerDetail(generics.RetrieveUpdateAPIView):
    queryset=Tracker.objects.select_related('developer')
    serializer_class=TrackerSerializer
    http_method_names=['get','patch','put','head','options']
    def update(self,request,*args,**kwargs):
        if not isinstance(request.data,dict):
            raise ValidationError('Send one tracker object.')
        check_fields(request.data)
        partial=kwargs.pop('partial',False)
        try:
            with transaction.atomic():
                lock_writes()
                obj=self.get_object()
                if not request.user.is_staff and obj.developer_id!=request.user.id:
                    raise PermissionDenied('Only staff or the assigned developer can edit this tracker.')
                serializer=self.get_serializer(obj,data=request.data,partial=partial)
                serializer.is_valid(raise_exception=True)
                if serializer.validated_data.get('tracker_no',obj.tracker_no)!=obj.tracker_no:
                    raise ValidationError({'tracker_no':'Tracker number is immutable.'})
                if not request.user.is_staff and serializer.validated_data.get('developer',obj.developer)!=request.user:
                    raise PermissionDenied('Only staff may reassign trackers.')
                serializer.save()
            return Response(serializer.data)
        except IntegrityError:
            return conflict()

class BulkImport(APIView):
    permission_classes=[IsAdminUser]
    mode='upsert'
    def post(self,request):
        records=request.data.get('records') if isinstance(request.data,dict) else request.data
        if not isinstance(records,list) or not 1<=len(records)<=1000:
            raise ValidationError({'records':'Provide a list containing 1–1000 tracker objects.'})
        errors=[]
        numbers=[]
        seen=set()
        for i,row in enumerate(records,1):
            if not isinstance(row,dict):
                errors.append({'row':i,'errors':{'record':'Expected an object.'}})
                continue
            no=row.get('tracker_no')
            if not isinstance(no,str) or not no.strip() or len(no.strip())>80:
                errors.append({'row':i,'errors':{'tracker_no':'A nonempty tracker number up to 80 characters is required.'}})
                continue
            no=no.strip()
            if no in seen:
                errors.append({'row':i,'tracker_no':no,'errors':{'tracker_no':'Duplicate tracker number in this batch.'}})
            seen.add(no)
            numbers.append(no)
            extra=set(row)-WRITE_FIELDS
            if extra:
                errors.append({'row':i,'tracker_no':no,'errors':{'fields':f"Unknown/read-only fields: {', '.join(sorted(extra))}"}})
        if errors:
            return Response({'detail':'Batch rejected. No changes committed.','errors':errors},status=400)
        try:
            with transaction.atomic():
                lock_writes()
                existing=Tracker.objects.select_related('developer').in_bulk(numbers,field_name='tracker_no')
                serializers=[]
                for i,(row,no) in enumerate(zip(records,numbers),1):
                    obj=existing.get(no)
                    if self.mode=='insert' and obj:
                        errors.append({'row':i,'tracker_no':no,'errors':{'tracker_no':'Already exists.'}}); continue
                    if self.mode=='update' and not obj:
                        errors.append({'row':i,'tracker_no':no,'errors':{'tracker_no':'Not found.'}}); continue
                    if not request.user.is_staff and (obj is None or obj.developer_id != request.user.id):
                        raise PermissionDenied(f'Only staff or the assigned developer can edit tracker {no}. No changes committed.')
                    s=TrackerSerializer(obj,data={**row,'tracker_no':no},partial=obj is not None)
                    if s.is_valid():
                        if not request.user.is_staff and s.validated_data.get('developer',obj.developer) != request.user:
                            raise PermissionDenied('Only staff may reassign trackers. No changes committed.')
                        serializers.append((s,obj is None))
                    else:
                        errors.append({'row':i,'tracker_no':no,'errors':s.errors})
                if errors:
                    return Response({'detail':'Batch rejected. No changes committed.','errors':errors},status=400)
                inserted=sum(1 for s,new in serializers if new)
                for s,new in serializers: s.save()
                updated=len(serializers)-inserted
            return Response({'mode':self.mode,'total':len(records),'inserted':inserted,'updated':updated},status=201 if self.mode=='insert' else 200)
        except IntegrityError:
            return conflict()

class InlineUpdate(BulkImport):
    # Separate from the staff-only integration endpoints; preserve the same
    # per-record permission rules as TrackerDetail and commit atomically.
    permission_classes=[IsAuthenticated]
    mode='update'

class TrackerFilters(APIView):
    def get(self,request):
        departments = list(Tracker.objects.order_by('department').values_list('department',flat=True).distinct())
        return Response({'departments':departments})

class Report(APIView):
    scope='dashboard'
    def get(self,request):
        qs=Tracker.objects.all()
        try:
            data=home_report(qs.filter(developer=request.user),request.query_params) if self.scope=='home' else dashboard_report(qs,request.query_params)
        except (ValueError,TypeError) as exc:
            raise ValidationError({'period':str(exc)})
        return Response(data)

class Developers(APIView):
    def get(self,request):
        return Response([{'username':u.username,'name':u.get_full_name() or u.username,'active':u.is_active}
                         for u in get_user_model().objects.order_by('username')])
