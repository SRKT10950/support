from django.urls import path
from . import api
urlpatterns=[
    path('trackers/',api.TrackerList.as_view(),name='api_trackers'),
    path('trackers/<int:pk>/',api.TrackerDetail.as_view(),name='api_tracker'),
    path('trackers/bulk/insert/',api.BulkImport.as_view(mode='insert'),name='bulk_insert'),
    path('trackers/bulk/update/',api.BulkImport.as_view(mode='update'),name='bulk_update'),
    path('trackers/bulk/upsert/',api.BulkImport.as_view(mode='upsert'),name='bulk_upsert'),
    path('reports/dashboard/',api.Report.as_view(scope='dashboard'),name='dashboard_report'),
    path('reports/home/',api.Report.as_view(scope='home'),name='home_report'),
    path('developers/',api.Developers.as_view(),name='developers'),
]
