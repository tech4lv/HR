"""
offboarding/urls.py

This module is used to register url mappings to functions
"""

from django.urls import path
from django.views.generic import RedirectView

from offboarding import views
from offboarding.cbv import resignation, resignation_tab

urlpatterns = [
    path(
        "",
        RedirectView.as_view(
            pattern_name="resignation-request-view", permanent=False
        ),
        name="offboarding-root",
    ),
    path(
        "individual-resignation-tab-list/<int:pk>/",
        resignation_tab.ResignationTabView.as_view(),
        name="individual-resignation-tab-list",
    ),
    path(
        "resignation-requests-view/",
        resignation.ResignationLettersView.as_view(),
        name="resignation-request-view",
    ),
    path(
        "list-resignation-requests/",
        resignation.ResignationListView.as_view(),
        name="list-resignation-request",
    ),
    path(
        "tab-resignation-requests/<int:pk>/",
        resignation_tab.ResignationTabView.as_view(),
        name="tab-resignation-requests",
    ),
    path(
        "tab-resignation-requests-detail-view/<int:pk>/",
        resignation_tab.ResignationTabDetailView.as_view(),
        name="tab-resignation-requests-detail-view",
    ),
    path(
        "nav-resignation-requests/",
        resignation.ResinationLettersNav.as_view(),
        name="nav-resignation-request",
    ),
    path(
        "resignation-requests-create/",
        resignation.ResignationLettersFormView.as_view(),
        name="resignation-requests-create",
    ),
    path(
        "resignation-requests-update/<int:pk>/",
        resignation.ResignationLettersFormView.as_view(),
        name="resignation-request-update",
    ),
    path(
        "resignation-requests-detail-view/<int:pk>/",
        resignation.ResignationLetterDetailView.as_view(),
        name="resignation-requests-detail-view",
    ),
    path(
        "resignation-requests-single-view/<int:id>/",
        views.request_single_view,
        name="resignation-request-single-view",
    ),
    path(
        "create-resignation-request/",
        views.create_resignation_request,
        name="create-resignation-request",
    ),
    path(
        "search-resignation-request/",
        views.search_resignation_request,
        name="search-resignation-request",
    ),
    path(
        "delete-resignation-request/",
        views.delete_resignation_request,
        name="delete-resignation-request",
    ),
    path("update-letter-status/", views.update_status, name="update-letter-status"),
    path(
        "cancel-resignation-request/<int:id>/",
        views.cancel_resignation_request,
        name="cancel-resignation-request",
    ),
    path(
        "resignation-cancellation-decision/<int:id>/<str:action>/",
        views.decide_resignation_cancellation_request,
        name="resignation-cancellation-decision",
    ),
    path(
        "resignation-request-view-comment/<int:letter_id>/",
        views.view_resignation_comment,
        name="resignation-request-view-comment",
    ),
    path(
        "resignation-request-add-comment/<int:letter_id>/",
        views.create_resignation_comment,
        name="resignation-request-add-comment",
    ),
    path(
        "resignation-request-delete-comment/<int:comment_id>/",
        views.delete_resignation_comment,
        name="resignation-request-delete-comment",
    ),
    path(
        "delete-resignation-comment-file/",
        views.delete_resignation_comment_file,
        name="delete-resignation-comment-file",
    ),
    path(
        "enable-resignation-request/",
        views.enable_resignation_request,
        name="enable-resignation-request",
    ),
    path(
        "offboarding-rules-view/",
        views.offboarding_rules_settings_view,
        name="offboarding-rules-view",
    ),
    path("get-notice-period/", views.get_notice_period, name="get-notice-period"),
    path(
        "get-notice-period-end-date/",
        views.get_notice_period_end_date,
        name="get-notice-period-end-date",
    ),
]
