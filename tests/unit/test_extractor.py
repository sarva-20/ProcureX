import pytest

from agents import extractor


class TestDetectDocType:
    def test_detects_resume(self):
        text = "Education Skills Bachelor Engineer"
        assert extractor.detect_doc_type(text) == "resume"

    def test_detects_invoice(self):
        text = "Invoice GST Total Amount Payment Due"
        assert extractor.detect_doc_type(text) == "invoice"

    def test_detects_research_paper(self):
        text = "Abstract Introduction Methodology Conclusion"
        assert extractor.detect_doc_type(text) == "research paper"

    def test_detects_legal_document(self):
        text = "Whereas Hereinafter Jurisdiction Plaintiff"
        assert extractor.detect_doc_type(text) == "legal document"

    def test_returns_generic_type_for_unknown_document(self):
        text = "This is an ordinary document with unrelated content."
        assert extractor.detect_doc_type(text) == "non-tender document"


class TestNotATenderError:
    def test_error_is_exception(self):
        error = extractor.NotATenderError("This is not a tender.")
        assert isinstance(error, Exception)

    def test_error_preserves_message(self):
        message = "This is not a tender."
        error = extractor.NotATenderError(message)
        assert str(error) == message


class FakeAgent:
    def __init__(self, response):
        self.response = response

    def __call__(self, prompt):
        return self.response


class TestRunExtractor:
    def test_returns_error_when_no_tender_text(self, monkeypatch):
        monkeypatch.setattr(
            extractor,
            "load_vectorstore",
            lambda collection_name: "",
        )

        result = extractor.run_extractor()

        assert result == {
            "error": "No tender text found. Please upload a valid PDF."
        }

    def test_rejects_non_tender_document(self, monkeypatch):
        monkeypatch.setattr(
            extractor,
            "load_vectorstore",
            lambda collection_name: (
                "Education Skills Bachelor Engineer "
                "Experience Summary Volunteer Achievement"
            ),
        )

        monkeypatch.setattr(
            extractor,
            "Agent",
            lambda **kwargs: FakeAgent("NO"),
        )

        with pytest.raises(extractor.NotATenderError):
            extractor.run_extractor()

    def test_allows_valid_tender_document(self, monkeypatch):
        tender_text = (
            "Tender Number: T-2026-001 "
            "Issuing Authority: Government Department "
            "Submission Deadline: 30 September 2026 "
            "Estimated Value: INR 10,000,000"
        )

        extracted_data = {
            "tender_title": "Supply of Equipment",
            "issuing_authority": "Government Department",
            "tender_number": "T-2026-001",
            "submission_deadline": "30 September 2026",
            "estimated_value_inr": "10000000",
        }

        monkeypatch.setattr(
            extractor,
            "load_vectorstore",
            lambda collection_name: tender_text,
        )

        agents = iter([
            FakeAgent("YES"),
            FakeAgent(str(extracted_data).replace("'", '"')),
        ])

        monkeypatch.setattr(
            extractor,
            "Agent",
            lambda **kwargs: next(agents),
        )

        result = extractor.run_extractor()

        assert result == extracted_data

    def test_continues_when_validation_fails(self, monkeypatch):
        tender_text = "Tender Number T-2026-001 Government Department"

        extracted_data = {
            "tender_title": "Equipment Tender",
            "issuing_authority": "Government Department",
            "tender_number": "T-2026-001",
            "submission_deadline": "30 September 2026",
            "estimated_value_inr": "5000000",
        }

        monkeypatch.setattr(
            extractor,
            "load_vectorstore",
            lambda collection_name: tender_text,
        )

        class FailingValidator:
            def __call__(self, prompt):
                raise RuntimeError("Validation service unavailable")

        agents = iter([
            FailingValidator(),
            FakeAgent(str(extracted_data).replace("'", '"')),
        ])

        monkeypatch.setattr(
            extractor,
            "Agent",
            lambda **kwargs: next(agents),
        )

        result = extractor.run_extractor()

        assert result == extracted_data

    def test_rejects_extraction_with_too_many_missing_fields(self, monkeypatch):
        tender_text = "Tender Number T-2026-001 Government Department"

        incomplete_data = {
            "tender_title": "Incomplete Tender",
            "issuing_authority": "N/A",
            "tender_number": "N/A",
            "submission_deadline": "N/A",
            "estimated_value_inr": "N/A",
        }

        monkeypatch.setattr(
            extractor,
            "load_vectorstore",
            lambda collection_name: tender_text,
        )

        agents = iter([
            FakeAgent("YES"),
            FakeAgent(str(incomplete_data).replace("'", '"')),
        ])

        monkeypatch.setattr(
            extractor,
            "Agent",
            lambda **kwargs: next(agents),
        )

        with pytest.raises(extractor.NotATenderError):
            extractor.run_extractor()