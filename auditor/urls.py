# auditor/urls.py
from django.urls import path

from auditor import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("api/audit/", views.AuditView.as_view(), name="audit"),
]