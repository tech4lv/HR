from django.urls import path

from projects import views

urlpatterns = [
    path("", views.project_list, name="project-list"),
    path("create/", views.project_form, name="project-create"),
    path("<int:pk>/", views.project_detail, name="project-detail"),
    path("<int:pk>/edit/", views.project_form, name="project-edit"),
    path("<int:pk>/assign/", views.assign_employee, name="project-assign"),
    path(
        "assignments/<int:pk>/end/",
        views.end_assignment,
        name="project-assignment-end",
    ),
]
