"""Save and load datasets."""

from collections.abc import Sequence

from sqlalchemy import Select, func, insert, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.orm import Session

from evalforge.models import DatasetVersion, TestCase
from evalforge.storage.tables import DatasetRow, DatasetVersionRow, TestCaseRow


class DatasetRepository:
    """Dataset queries. The caller controls the transaction."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def add_version(
        self, name: str, cases: Sequence[TestCase], content_hash: str
    ) -> tuple[DatasetVersion, bool]:
        """Return the version with this content, and whether it was created now."""
        self._session.execute(
            postgres_insert(DatasetRow).values(name=name).on_conflict_do_nothing()
        )
        # The lock makes concurrent imports of one dataset take turns choosing a version number.
        dataset_id = self._session.scalars(
            select(DatasetRow.id).where(DatasetRow.name == name).with_for_update()
        ).one()

        existing = self._session.scalars(
            select(DatasetVersionRow).where(
                DatasetVersionRow.dataset_id == dataset_id,
                DatasetVersionRow.content_hash == content_hash,
            )
        ).one_or_none()
        if existing:
            return _to_model(name, existing), False

        latest = self._session.scalar(
            select(func.max(DatasetVersionRow.version)).where(
                DatasetVersionRow.dataset_id == dataset_id
            )
        )
        row = DatasetVersionRow(
            dataset_id=dataset_id,
            version=(latest or 0) + 1,
            content_hash=content_hash,
            case_count=len(cases),
        )
        self._session.add(row)
        self._session.flush()
        self._session.execute(
            insert(TestCaseRow),
            [
                {
                    "dataset_version_id": row.id,
                    "case_id": case.id,
                    "position": position,
                    "input": case.input,
                    "has_expected_output": case.has_expected_output,
                    "expected_output": case.expected_output,
                    "metadata_": case.metadata,
                }
                for position, case in enumerate(cases)
            ],
        )
        return _to_model(name, row), True

    def list_latest(self) -> list[DatasetVersion]:
        """Return the latest version of every dataset, sorted by name."""
        query = (
            _version_query()
            .ext(distinct_on(DatasetRow.name))
            .order_by(DatasetRow.name, DatasetVersionRow.version.desc())
        )
        return [_to_model(name, row) for name, row in self._session.execute(query)]

    def find(
        self, name: str, version: int | None = None
    ) -> tuple[DatasetVersion, list[TestCase]] | None:
        """Return one version with its cases; the latest one if no version is given."""
        query = _version_query().where(DatasetRow.name == name)
        if version is not None:
            query = query.where(DatasetVersionRow.version == version)
        found = self._session.execute(
            query.order_by(DatasetVersionRow.version.desc()).limit(1)
        ).one_or_none()
        if found is None:
            return None
        row = found[1]
        cases = self._session.scalars(
            select(TestCaseRow)
            .where(TestCaseRow.dataset_version_id == row.id)
            .order_by(TestCaseRow.position)
        )
        return _to_model(name, row), [_to_case(case) for case in cases]


def _version_query() -> Select[str, DatasetVersionRow]:
    return select(DatasetRow.name, DatasetVersionRow).join(
        DatasetVersionRow, DatasetVersionRow.dataset_id == DatasetRow.id
    )


def _to_model(name: str, row: DatasetVersionRow) -> DatasetVersion:
    return DatasetVersion(
        name=name,
        version=row.version,
        content_hash=row.content_hash,
        case_count=row.case_count,
        created_at=row.created_at,
    )


def _to_case(row: TestCaseRow) -> TestCase:
    fields = {"id": row.case_id, "input": row.input, "metadata": row.metadata_}
    if row.has_expected_output:
        fields["expected_output"] = row.expected_output
    return TestCase.model_validate(fields)
