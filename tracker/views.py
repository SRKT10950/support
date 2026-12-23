import calendar
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.contrib import messages
from .models import Tracker, TrackerSettings

@login_required
def home(request):
    in_progress = Tracker.objects.filter(developer=request.user, status=Tracker.Status.IN_PROGRESS)
    return render(request, 'tracker/home.html', {
        'in_progress_tickets': list(in_progress[:10]),
        'in_progress_count': in_progress.count(),
    })
@login_required
def dashboard(request):
    return render(request,'tracker/dashboard.html')
@login_required
def trackers(request):
    return render(request,'tracker/trackers.html',{'status_choices': Tracker.Status.choices})

@login_required
def settings_page(request):
    if not request.user.is_staff:
        raise PermissionDenied
    obj=TrackerSettings.current()
    if request.method=='POST':
        try:
            month=int(request.POST.get('fiscal_year_start_month',''))
            if not 1<=month<=12:
                raise ValueError()
        except ValueError:
            messages.error(request,'Choose a valid month.')
        else:
            obj.fiscal_year_start_month=month
            obj.save(update_fields=['fiscal_year_start_month'])
            messages.success(request,'Fiscal year setting saved.')
            return redirect('settings')
    return render(request,'tracker/settings.html',{'settings':obj,'months':list(enumerate(calendar.month_name))[1:]})

def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        return JsonResponse({'status':'ok'})
    except Exception:
        return JsonResponse({'status':'unavailable'},status=503)
