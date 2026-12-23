from django.contrib import admin
from .models import Tracker, TrackerSettings

@admin.register(Tracker)
class TrackerAdmin(admin.ModelAdmin):
    list_display = ('tracker_no','subject','developer','department','status','external_status','created_date','approver_name','estimated_hrs')
    list_filter = ('status','department','developer','created_date')
    search_fields = ('tracker_no','subject','description','department','developer__username','owner','approver_name','external_status','release_pull_request')
    autocomplete_fields = ('developer',)
    readonly_fields = ('inserted_at','updated_at')
    list_per_page = 100

@admin.register(TrackerSettings)
class TrackerSettingsAdmin(admin.ModelAdmin):
    list_display = ('fiscal_year_start_month',)
    def has_add_permission(self,request):
        return not TrackerSettings.objects.exists() and super().has_add_permission(request)
    def has_delete_permission(self,request,obj=None):
        return False

admin.site.site_header = 'Support Tracker Administration'
admin.site.site_title = 'Support Tracker'
