package dio.budgeting.domain;

public class Transaction {
    private final TransactionId id;
    private final String description;
    private final long amount;
    private final Category category;

    public Transaction(TransactionId id, String description, long amount, Category category) {
        if (id == null || id.uuid() == null) {
            throw new InvalidTransactionException("O identificador da transação é obrigatório.");
        }
        if (description == null || description.isBlank()) {
            throw new InvalidTransactionException("A descrição da despesa é obrigatória.");
        }
        String normalizedDescription = description.strip();
        if (normalizedDescription.length() > 255) {
            throw new InvalidTransactionException("A descrição deve ter até 255 caracteres.");
        }
        if (amount <= 0) {
            throw new InvalidTransactionException("O valor em centavos deve ser maior que zero.");
        }
        if (category == null) {
            throw new InvalidTransactionException("A categoria da despesa é obrigatória.");
        }
        this.id = id;
        this.description = normalizedDescription;
        this.amount = amount;
        this.category = category;
    }

    public Transaction(String description, long amount, Category category) {
        this(new TransactionId(), description, amount, category);
    }

    public TransactionId getId() {
        return id;
    }

    public String getDescription() {
        return description;
    }

    public long getAmount() {
        return amount;
    }

    public Category getCategory() {
        return category;
    }
}
