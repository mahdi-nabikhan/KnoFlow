class IdentityError(Exception):
    """خطای پایه ماژول identity."""


class EmailAlreadyExistsError(IdentityError):
    """ایمیل قبلاً در سیستم ثبت شده است."""


class TenantSlugAlreadyExistsError(IdentityError):
    """اسلاگ سازمان قبلاً ثبت شده است."""


class InvalidCredentialsError(IdentityError):
    """ایمیل یا رمز عبور نادرست است."""


class InactiveAccountError(IdentityError):
    """حساب کاربری یا سازمان غیرفعال است."""


class InvalidTokenError(IdentityError):
    """توکن نامعتبر یا منقضی شده است."""
