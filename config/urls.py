from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include
from tracker import views
urlpatterns = [
    path('',views.home,name='home'), path('dashboard/',views.dashboard,name='dashboard'),
    path('trackers/',views.trackers,name='trackers'), path('settings/',views.settings_page,name='settings'),
    path('login/',auth_views.LoginView.as_view(template_name='registration/login.html'),name='login'),
    path('logout/',auth_views.LogoutView.as_view(),name='logout'),
    path('password/',auth_views.PasswordChangeView.as_view(template_name='registration/password.html',success_url='/'),name='password'),
    path('admin/',admin.site.urls), path('api/v1/',include('tracker.urls')),
    path('health/',views.health,name='health'),
]
