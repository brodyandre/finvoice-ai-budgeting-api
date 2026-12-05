package dio.budgeting.infrastructure.http.request;

import dio.budgeting.application.input.PersistTransactionInput;
import dio.budgeting.domain.Category;

import java.math.BigDecimal;

public record TransactionRequest(String description, Category category, BigDecimal amount) {
    public PersistTransactionInput toInput() {
        return PersistTransactionInput.fromCents(description, amount, category);
    }
}
