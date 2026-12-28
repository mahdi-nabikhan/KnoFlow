class CreditLedgerError(Exception):
    """کلاس پایه خطاهای دامنه دفتر کل اعتبار."""


class WalletNotFoundError(CreditLedgerError):
    """زمانی که کیف‌پول برای مستأجر یافت نشود."""


class InsufficientCreditsError(CreditLedgerError):
    """زمانی که موجودی کیف‌پول برای کسر اعتبار کافی نباشد."""

    def __init__(self, *, current_balance: int, requested_amount: int) -> None:
        self.current_balance = current_balance
        self.requested_amount = requested_amount
        super().__init__(
            f"Insufficient credits: balance={current_balance}, requested={requested_amount}"
        )


class IdempotencyKeyConflictError(CreditLedgerError):
    """زمانی که یک Idempotency-Key با مبلغ یا نوع تراکنش متفاوت دوباره ارسال شود."""
