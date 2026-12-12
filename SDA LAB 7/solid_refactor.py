"""Campus Event Registration System - refactored using SOLID principles.

Sections:
  1. Domain model        (Registration)
  2. SRP                 (FeeCalculator, RegistrationRepository, RegistrationService)
  3. OCP                 (PaymentMethod + Card/Cash/Wallet)
  4. LSP                 (Ticket, Refundable, RefundableTicket, NonRefundableTicket)
  5. ISP                 (EmailSender, ConsoleSender, Notifier + concrete notifiers)
  6. DIP                 (RegistrationService receives abstractions via constructor)
  7. Driver / tests      (main)
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass


# ---------------------------------------------------------------- 1. Domain
@dataclass(frozen=True)
class Registration:
    """A saved registration: who, which event, how many seats, what was paid."""
    student: str
    event: str
    seats: int
    amount: int


# ------------------------------------------------------------------- 2. SRP
class FeeCalculator:
    """Only responsibility: compute the final fee (PKR) from seats + category."""
    BASE_FEE_PER_SEAT = 1000
    DISCOUNT_PERCENT = {"student": 20, "regular": 0}

    def calculate(self, seats, category):
        gross = seats * self.BASE_FEE_PER_SEAT
        discount = self.DISCOUNT_PERCENT.get(category, 0)
        return gross * (100 - discount) // 100


class RegistrationRepository(ABC):
    """Contract for storing registrations."""

    @abstractmethod
    def save(self, registration):
        ...


class InMemoryRegistrationRepository(RegistrationRepository):
    """Fake repository: keeps registrations in a list and prints a message."""

    def __init__(self):
        self.saved = []

    def save(self, registration):
        self.saved.append(registration)
        print(f"Saving registration: {registration.student} -> {registration.event}"
              f" ({registration.seats} seats, PKR {registration.amount})")


# ------------------------------------------------------------------- 3. OCP
class PaymentMethod(ABC):
    """Common payment contract. New methods = new subclasses, no other edits."""

    @abstractmethod
    def process_payment(self, amount):
        """Process the payment; return True on success."""


class CardPayment(PaymentMethod):
    def process_payment(self, amount):
        print(f"Card payment: PKR {amount}")
        return True


class CashPayment(PaymentMethod):
    def process_payment(self, amount):
        print(f"Cash payment: PKR {amount}")
        return True


class WalletPayment(PaymentMethod):
    """Added later as a NEW class - RegistrationService is untouched."""

    def process_payment(self, amount):
        print(f"Wallet payment: PKR {amount}")
        return True


# ------------------------------------------------------------------- 4. LSP
class Ticket(ABC):
    """Base contract: only what EVERY ticket can honour (data + price)."""
    PRICE_PER_SEAT = 1000

    def __init__(self, event, seats):
        self.event = event
        self.seats = seats

    def price(self):
        return self.seats * self.PRICE_PER_SEAT

    @abstractmethod
    def label(self):
        ...


class Refundable(ABC):
    """Capability: supports refunds. Only refundable tickets expose refund()."""

    @abstractmethod
    def refund(self):
        ...


class RefundableTicket(Ticket, Refundable):
    def label(self):
        return f"Refundable ticket for {self.event}"

    def refund(self):
        print(f"Refund processed: PKR {self.price()} for {self.event}")
        return self.price()


class NonRefundableTicket(Ticket):
    def label(self):
        return f"Non-refundable ticket for {self.event}"


def refund_if_supported(ticket):
    """Client code checks the capability instead of calling refund() blindly."""
    if isinstance(ticket, Refundable):
        return ticket.refund()
    print(f"{ticket.label()}: refunds not supported - no refund attempted")
    return None


# ------------------------------------------------------------------- 5. ISP
class EmailSender(ABC):
    @abstractmethod
    def send_email(self, message):
        ...


class ConsoleSender(ABC):
    @abstractmethod
    def send_console(self, message):
        ...


class Notifier(ABC):
    """The single, small contract the registration workflow needs."""

    @abstractmethod
    def notify(self, message):
        ...


class EmailNotifier(EmailSender, Notifier):
    def send_email(self, message):
        print("EMAIL:", message)

    def notify(self, message):
        self.send_email(message)


class ConsoleNotifier(ConsoleSender, Notifier):
    def send_console(self, message):
        print("CONSOLE:", message)

    def notify(self, message):
        self.send_console(message)


# ------------------------------------------------------------------- 6. DIP
class RegistrationService:
    """Coordinates: calculate fee -> pay -> save -> notify.

    Depends only on abstractions, all supplied through the constructor.
    """

    def __init__(self, fee_calculator, payment_method, repository, notifier):
        self._fees = fee_calculator
        self._payment = payment_method
        self._repository = repository
        self._notifier = notifier

    def register(self, student, event, seats, category):
        amount = self._fees.calculate(seats, category)
        if not self._payment.process_payment(amount):
            print("Payment failed - registration not saved")
            return None
        registration = Registration(student, event, seats, amount)
        self._repository.save(registration)
        self._notifier.notify(f"Registration confirmed for {student}: "
                              f"{seats} seat(s) at {event}")
        return registration


# ------------------------------------------------------------- 7. Driver
def main():
    fees = FeeCalculator()
    repo = InMemoryRegistrationRepository()

    print("=== Fee checks ===")
    assert fees.calculate(2, "student") == 1600
    assert fees.calculate(2, "regular") == 2000
    print("Fee assertions passed (student 2 seats = 1600, regular = 2000)")

    print("\n=== Scenario 1: student, 2 seats, CardPayment, EmailNotifier ===")
    service = RegistrationService(fees, CardPayment(), repo, EmailNotifier())
    r1 = service.register("Ayesha", "Tech Symposium", 2, "student")
    assert r1.amount == 1600

    print("\n=== Scenario 2: regular, CashPayment, EmailNotifier ===")
    service = RegistrationService(fees, CashPayment(), repo, EmailNotifier())
    r2 = service.register("Bilal", "Career Fair", 2, "regular")
    assert r2.amount == 2000

    print("\n=== Scenario 3: WalletPayment (new class), switch to ConsoleNotifier ===")
    service = RegistrationService(fees, WalletPayment(), repo, ConsoleNotifier())
    r3 = service.register("Hira", "Hackathon", 1, "student")
    assert r3.amount == 800

    assert repo.saved == [r1, r2, r3]
    print(f"\nRepository holds {len(repo.saved)} registrations")

    print("\n=== Tickets: LSP ===")
    for ticket in (RefundableTicket("Tech Symposium", 2),
                   NonRefundableTicket("Career Fair", 1)):
        print(f"{ticket.label()} - price PKR {ticket.price()}")
        refund_if_supported(ticket)

    assert not hasattr(NonRefundableTicket("X", 1), "refund")
    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
