"""ImportService: streaming import -> validation -> strict/tolerant policy -> export."""

import logging
from collections.abc import Iterator
from pathlib import Path

from finance_tracker.config import AppConfig
from finance_tracker.context_managers import OperationTimer
from finance_tracker.exceptions import RecordValidationError
from finance_tracker.exporters import JsonExporter, OperationExporter, export_errors, export_summary
from finance_tracker.models import ImportStatistics, Operation
from finance_tracker.readers import RecordReader, reader_for
from finance_tracker.validators import OperationValidator

logger = logging.getLogger(__name__)


class ImportService:
    def __init__(
        self,
        config: AppConfig,
        reader: RecordReader | None = None,
        exporter: OperationExporter | None = None,
    ) -> None:
        self.config = config
        self.reader = reader or reader_for(config.input.path)
        self.exporter = exporter or JsonExporter(backup=config.output.backup_existing)
        self.validator = OperationValidator(config.validation)
        self.stats = ImportStatistics()

    def iter_valid(self, path: Path | None = None) -> Iterator[Operation]:
        """Потоково читає записи і повертає лише валідні.

        strict (skip_invalid=False): перший некоректний запис -> RecordValidationError.
        tolerant (skip_invalid=True): запис пропускається, помилка логується та рахується.
        """
        source = path or self.config.input.path
        for line_number, record in self.reader.read(source, self.config.input.encoding):
            self.stats.total += 1
            try:
                operation = self.validator.validate(line_number, record)
            except RecordValidationError as error:
                self.stats.invalid += 1
                self.stats.errors.append(str(error))
                if not self.config.validation.skip_invalid:
                    logger.error("Strict mode: stopping on invalid record (%s)", error)
                    raise
                # у log пишемо лише номер рядка, поле і причину — без опису та інших персональних даних
                logger.warning("Skipped invalid record: line %s, field %s", error.line_number, error.field)
                continue
            self.stats.register(operation)
            yield operation

    def run(self) -> ImportStatistics:
        output = self.config.output
        logger.info(
            "Import started: input=%s mode=%s",
            self.config.input.path.name,
            "tolerant" if self.config.validation.skip_invalid else "strict",
        )
        with OperationTimer("import and export"):
            exported = self.exporter.export(self.iter_valid(), output.json_path)
        if self.stats.errors:
            export_errors(self.stats.errors, output.errors_path)
        export_summary(self.stats.to_dict(), output.summary_path)
        logger.info(
            "Import finished: total=%s valid=%s invalid=%s exported=%s",
            self.stats.total,
            self.stats.valid,
            self.stats.invalid,
            exported,
        )
        return self.stats
