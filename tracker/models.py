from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone

class Tracker(models.Model):
    class Status(models.TextChoices):
        OPEN = 'Open', 'Open'
        IN_PROGRESS = 'In Progress', 'In Progress'
        IN_UAT = 'In UAT', 'In UAT'
        PENDING_FOR_DEPLOYMENT = 'Pending For Deployment', 'Pending For Deployment'
        UNDER_DISCUSSION = 'Under Discussion', 'Under Discussion'
        ON_HOLD = 'On Hold', 'On Hold'
        CLOSED = 'Closed', 'Closed'
        REJECTED = 'Rejected', 'Rejected'
    tracker_no = models.CharField(max_length=80, unique=True, verbose_name='Tracker No.')
    department = models.CharField(max_length=120, db_index=True)
    subject = models.CharField(max_length=500)
    description = models.TextField(blank=True, default='')
    type_of_request = models.CharField(max_length=120)
    developer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='trackers')
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.OPEN, db_index=True)
    external_status = models.TextField(blank=True, default='', verbose_name='External Status')
    expected_prod_deployment_date = models.DateField(null=True,blank=True)
    prod_deployment_date = models.DateField(null=True,blank=True)
    business_approval_date = models.DateField(null=True,blank=True)
    release_pull_request = models.CharField(max_length=500,blank=True,default='')
    created_date = models.DateField(default=timezone.localdate,db_index=True)
    owner = models.CharField(max_length=150)
    approver_name = models.CharField(max_length=150, blank=True, default='')
    estimated_hrs = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True,
                                       validators=[MinValueValidator(0)], verbose_name='Estimated Hrs')
    inserted_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        ordering = ['-inserted_at','-id']
        indexes = [
            models.Index(fields=['-inserted_at','-id'],name='tracker_recent_idx'),
            models.Index(fields=['developer','created_date'],name='tracker_dev_date_idx'),
            models.Index(fields=['created_date','status'],name='tracker_date_status_idx'),
        ]
        constraints = [models.CheckConstraint(condition=models.Q(status__in=['Open','In Progress','In UAT','Pending For Deployment','Under Discussion','On Hold','Closed','Rejected']),name='tracker_valid_status'),
                       models.CheckConstraint(condition=models.Q(estimated_hrs__isnull=True)|models.Q(estimated_hrs__gte=0),
                                              name='tracker_nonnegative_estimated_hrs')]
    def __str__(self):
        return f'{self.tracker_no} — {self.subject}'

class TrackerSettings(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True,default=1,editable=False)
    fiscal_year_start_month = models.PositiveSmallIntegerField(default=4,validators=[MinValueValidator(1),MaxValueValidator(12)])
    class Meta:
        verbose_name_plural = 'Tracker settings'
        constraints = [models.CheckConstraint(condition=models.Q(id=1),name='tracker_single_settings'),
                       models.CheckConstraint(condition=models.Q(fiscal_year_start_month__gte=1,fiscal_year_start_month__lte=12),name='tracker_valid_fy_month')]
    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(id=1)
        return obj
    def __str__(self):
        return 'Application settings'
