"""Keep the current salary assignment in step with the employee's basic salary."""

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.employees.models import Employee

from .models import EmployeeSalary


@receiver(post_save, sender=Employee, dispatch_uid="payroll_sync_base_salary")
def sync_current_base_salary(sender, instance, **kwargs):
    if instance.base_salary and instance.base_salary > 0:
        EmployeeSalary.objects.filter(employee=instance, is_current=True).exclude(
            base_salary=instance.base_salary
        ).update(base_salary=instance.base_salary)
