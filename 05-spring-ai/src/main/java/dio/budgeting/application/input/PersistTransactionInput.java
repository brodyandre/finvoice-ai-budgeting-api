package dio.budgeting.application.input;

import dio.budgeting.domain.Category;
import dio.budgeting.domain.InvalidTransactionException;

import java.math.BigDecimal;

public record PersistTransactionInput(String description, long amount, Category category) {
    // Validate the external number before converting it to the internal integer-cent contract.
    public static PersistTransactionInput fromCents(String description, BigDecimal amount, Category category) {
        if (amount == null) {
            throw new InvalidTransactionException("O valor em centavos é obrigatório.");
        }
        try {
            return new PersistTransactionInput(description, amount.longValueExact(), category);
        } catch (ArithmeticException exception) {
            throw new InvalidTransactionException("Informe centavos inteiros dentro do intervalo suportado.");
        }
    }
}
