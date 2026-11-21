from celery import shared_task


@shared_task(name="apps.leaves.tasks.allocate_new_year_balances", acks_late=True)
def allocate_new_year_balances(year=None):
    """Create the new year's leave balances (with carry-forward) on 1 January."""
    from apps.core.utils import local_today

    from .services import allocate_year

    return {"created": allocate_year(year or local_today().year)}
