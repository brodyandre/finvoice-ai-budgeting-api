package dio.budgeting;

import dio.budgeting.application.PersistTransactionUseCase;
import dio.budgeting.application.input.PersistTransactionInput;
import dio.budgeting.application.output.TransactionOutput;
import dio.budgeting.domain.Category;
import dio.budgeting.domain.InvalidTransactionException;
import dio.budgeting.domain.Transaction;
import dio.budgeting.domain.TransactionId;
import dio.budgeting.domain.TransactionRepository;
import dio.budgeting.infrastructure.ai.PersistTransactionTool;
import dio.budgeting.infrastructure.http.TransactionExceptionHandler;
import dio.budgeting.infrastructure.http.response.TransactionResponse;
import dio.budgeting.infrastructure.http.request.TransactionRequest;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

class FinVoiceTransactionTest {
    private TransactionRepository repository;
    private PersistTransactionUseCase useCase;

    @BeforeEach
    void setUp() {
        repository = mock(TransactionRepository.class);
        when(repository.save(any(Transaction.class))).thenAnswer(invocation -> invocation.getArgument(0));
        useCase = new PersistTransactionUseCase(repository);
    }

    @Test
    void validTransactionIsSavedAndReturnedInReais() {
        var output = useCase.execute(new PersistTransactionInput("  Combustível  ", 8590, Category.AUTO));
        assertEquals("Combustível", output.description());
        assertEquals("AUTO", output.category());
        assertEquals(new BigDecimal("85.90"), output.value());
        assertEquals(new BigDecimal("85.90"), TransactionResponse.from(output).amount());
        verify(repository).save(argThat(transaction -> transaction.getAmount() == 8590));
    }

    @ParameterizedTest
    @ValueSource(longs = {0, -1, -5000, Long.MIN_VALUE})
    void invalidAmountNeverReachesRepository(long amount) {
        assertThrows(InvalidTransactionException.class,
                () -> useCase.execute(new PersistTransactionInput("Mercado", amount, Category.GROCERIES)));
        verify(repository, never()).save(any());
    }

    @Test
    void blankDescriptionIsRejected() {
        assertThrows(InvalidTransactionException.class,
                () -> useCase.execute(new PersistTransactionInput("  \t ", 500, Category.PHARMA)));
        verify(repository, never()).save(any());
    }

    @Test
    void nullDescriptionIsRejected() {
        assertThrows(InvalidTransactionException.class,
                () -> useCase.execute(new PersistTransactionInput(null, 500, Category.PHARMA)));
        verify(repository, never()).save(any());
    }

    @Test
    void longDescriptionIsRejected() {
        assertThrows(InvalidTransactionException.class,
                () -> useCase.execute(new PersistTransactionInput("x".repeat(256), 500, Category.PHARMA)));
        verify(repository, never()).save(any());
    }

    @Test
    void missingCategoryIsRejected() {
        assertThrows(InvalidTransactionException.class,
                () -> useCase.execute(new PersistTransactionInput("Mercado", 500, null)));
        verify(repository, never()).save(any());
    }

    @Test
    void missingInputIsRejected() {
        assertThrows(InvalidTransactionException.class, () -> useCase.execute(null));
        verify(repository, never()).save(any());
    }

    @Test
    void invalidRehydratedIdentifierIsRejected() {
        assertThrows(InvalidTransactionException.class,
                () -> new Transaction(new TransactionId(null), "Mercado", 500, Category.GROCERIES));
    }

    @Test
    void oneCentRemainsExact() {
        assertEquals(new BigDecimal("0.01"),
                TransactionOutput.from(new Transaction("Mercado", 1, Category.GROCERIES)).value());
    }

    @Test
    void maximumLongRemainsExact() {
        assertEquals(new BigDecimal("92233720368547758.07"),
                TransactionOutput.from(new Transaction("Mercado", Long.MAX_VALUE, Category.GROCERIES)).value());
    }

    @Test
    void aiToolReturnsFailureWithoutSavingInvalidAmount() {
        var result = new PersistTransactionTool(useCase).execute("Mercado", new BigDecimal("-500"), Category.GROCERIES);
        assertFalse(result.success());
        assertNull(result.transaction());
        assertTrue(result.message().contains("maior que zero"));
        verify(repository, never()).save(any());
    }

    @Test
    void aiToolReturnsSuccessOnlyAfterSave() {
        var result = new PersistTransactionTool(useCase).execute("Mercado", new BigDecimal("1299"), Category.GROCERIES);
        assertTrue(result.success());
        assertEquals(new BigDecimal("12.99"), result.transaction().value());
        verify(repository).save(any());
    }

    @Test
    void aiToolDoesNotMaskInfrastructureFailure() {
        when(repository.save(any())).thenThrow(new IllegalStateException("database unavailable"));
        assertThrows(IllegalStateException.class,
                () -> new PersistTransactionTool(useCase).execute("Mercado", new BigDecimal("1299"), Category.GROCERIES));
    }

    @ParameterizedTest
    @ValueSource(strings = {"85.90", "9223372036854775808", "-9223372036854775809"})
    void externalAmountCannotBeRoundedOrOverflow(String amount) {
        var request = new TransactionRequest("Mercado", Category.GROCERIES, new BigDecimal(amount));
        assertThrows(InvalidTransactionException.class, () -> useCase.execute(request.toInput()));
        var result = new PersistTransactionTool(useCase)
                .execute("Mercado", new BigDecimal(amount), Category.GROCERIES);
        assertFalse(result.success());
        verify(repository, never()).save(any());
    }

    @Test
    void missingExternalAmountIsRejected() {
        assertThrows(InvalidTransactionException.class,
                () -> new TransactionRequest("Mercado", Category.GROCERIES, null).toInput());
        assertFalse(new PersistTransactionTool(useCase).execute("Mercado", null, Category.GROCERIES).success());
        verify(repository, never()).save(any());
    }

    @Test
    void domainErrorProducesBadRequestProblem() {
        var problem = new TransactionExceptionHandler().handleInvalidTransaction(
                new InvalidTransactionException("Valor inválido."));
        assertEquals(400, problem.getStatus());
        assertEquals("Valor inválido.", problem.getDetail());
    }
}
