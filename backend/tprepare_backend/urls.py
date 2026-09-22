from django.contrib import admin
from django.urls import include, path

from core import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("allauth.urls")),
    path("api/health/", views.health),
    path("api/auth/register/", views.register),
    path("api/auth/login/", views.login),
    path("api/auth/me/", views.me),
    path("api/auth/logout/", views.logout),
    path("api/auth/social/session/", views.social_session),
    path("api/auth/profile/", views.profile),
    path("api/auth/change-password/", views.change_password),
    path("api/subjects/", views.subjects),
    path("api/subjects/<str:subject_id>/", views.subject_detail),
    path("api/subjects/<str:subject_id>/stats/", views.subject_stats),
    path("api/subjects/<str:subject_id>/tests/", views.create_test),
    path("api/tests/<str:test_id>/", views.test_detail),
    path("api/tests/<str:test_id>/submit/", views.submit_test),
    path("api/results/", views.results),
    path("api/results/<str:result_id>/", views.result_detail),
    path("api/admin/overview/", views.admin_overview),
    path("api/admin/users/", views.admin_users),
    path("api/admin/users/<str:user_id>/", views.admin_user_detail),
    path("api/audit/", views.audit_records),
    path("api/admin/backup/", views.backup),
]
