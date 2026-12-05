package dio.budgeting.infrastructure.ai;

import dio.budgeting.application.PersistTransactionUseCase;
import dio.budgeting.application.input.PersistTransactionInput;
import dio.budgeting.application.output.TransactionOutput;
import dio.budgeting.domain.Category;
import dio.budgeting.domain.InvalidTransactionException;
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

import java.math.BigDecimal;

@Component
public class PersistTransactionTool {
    private final PersistTransactionUseCase useCase;

    public PersistTransactionTool(PersistTransactionUseCase useCase) {
        this.useCase = useCase;
    }

    @Tool(name = "persist-transaction", description = "Registra uma despesa válida na aplicação de orçamento")
    public ToolResult execute(
            @ToolParam(description = "Descrição da despesa") String description,
            @ToolParam(description = "Valor em centavos inteiros positivos. Ex.: R$ 85,90 = 8590") BigDecimal amount,
            @ToolParam(description = "Categoria GROCERIES (mercado), PHARMA (farmácia) ou AUTO (automóvel)") Category category) {
        try {
            var output = useCase.execute(PersistTransactionInput.fromCents(description, amount, category));
            return new ToolResult(true, "Despesa registrada.", output);
        } catch (InvalidTransactionException exception) {
            return new ToolResult(false, exception.getMessage(), null);
        }
    }

    public record ToolResult(boolean success, String message, TransactionOutput transaction) {}
}
