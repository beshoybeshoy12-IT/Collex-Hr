"""Password rules beyond Django's own."""

import re

from django.core.exceptions import ValidationError

# Arabic letters, marks and digits (incl. presentation forms): a password is typed in Latin
# letters, so an Arabic keyboard layout left on by mistake can't make a password nobody can type again.
ARABIC = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\uFB50-\uFDFF\uFE70-\uFEFF]")


class NoArabicPasswordValidator:
    def validate(self, password, user=None):
        if ARABIC.search(password or ""):
            raise ValidationError("The password cannot contain Arabic characters.", code="password_arabic")

    def get_help_text(self):
        return "The password cannot contain Arabic characters."
