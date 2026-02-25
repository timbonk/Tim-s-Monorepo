"""
URL configuration for giga_support project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.urls.conf import include
from two_factor.admin import AdminSiteOTPRequired
from two_factor.urls import urlpatterns as tf_urls
from . import views

# Replace the default admin site with 2FA-protected version
admin.site.__class__ = AdminSiteOTPRequired

urlpatterns = [
    path('', views.health_check, name='root_health_check'), # required for Azure Always on
    path('', include(tf_urls)),
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('analytics/', include('analytics.urls')),
    path('external/', include('external.urls')),
    path('agents/', include('agents.urls')),
    path('knowledge_base/', include('knowledge_base.urls')),
    path('tasks/', include('tasks.urls')),
    path('actions/', include('actions.urls')),
    path('tags/', include('tags.urls')),
    path('custom_fields/', include('custom_fields.urls')),
    path('qa/', include('qa.urls')),
    path('integrations/', include('integrations.urls')),
    path('voices/', include('voices.urls')),
    path('internal/bootstrap/', include('bootstrap_keys.urls')),
    path('notifications/', include('notifications.urls')),
    path('secrets/', include('credentials.urls')),
    path('health', views.health_check, name='health_check'),
]
