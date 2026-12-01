from unittest.mock import patch

import fme
import pytest
from fmeobjects import FMEFeature

from fmetools.plugins import (
    FMEEnhancedTransformer,
    FMESimplifiedReader,
    FMESimplifiedWriter,
)


class MockReader(FMESimplifiedReader):
    def read(self):
        return None

    def readSchema(self):
        return None


@pytest.mark.parametrize(
    "max_features,max_features_per_feature_type,expected",
    [
        (0, 0, None),
        (0, 7, 7),
        (7, 0, 7),
        (5, 10, 5),
        (10, 5, 5),
        (5, 5, 5),
    ],
)
def test_reader_max_features(max_features, max_features_per_feature_type, expected):
    """The reader caps ``max_features`` using MAX_FEATURES and MAX_FEATURES_PER_FEATURE_TYPE."""
    with patch("pluginbuilder.FMEMappingFile") as mf, MockReader("T", "K", mf) as rdr:
        rdr._directives = {
            "MAX_FEATURES": max_features,
            "MAX_FEATURES_PER_FEATURE_TYPE": max_features_per_feature_type,
        }
        rdr._feature_types = ["A", "B"]
        with patch.object(
            rdr, "data_features_for_feature_type_generator", return_value=iter(())
        ) as mock_gen:
            list(rdr.read_features_generator())
        assert mock_gen.call_count == 2
        for call in mock_gen.call_args_list:
            assert call.kwargs["max_features"] == expected


def test_reader():
    """Sanity check for reader instantiation and various lifecycle calls."""
    with patch("pluginbuilder.FMEMappingFile") as mf, MockReader("T", "K", mf) as rdr:

        def startIteration():
            mf.nextLineWithFilter.side_effect = [["foo", "bar"], None]

        mf.startIteration.side_effect = startIteration

        rdr.open("foobar", [])
        rdr.setConstraints(FMEFeature())
        rdr.open("foobar", [])
        rdr.readGenerator()
        rdr.readSchemaGenerator()
        rdr.abort()
        rdr.abort()
        rdr.close()
        rdr.close()


class MockWriter(FMESimplifiedWriter):
    def multiFileWriter(self):
        return False

    def write(self, feature):
        pass


def test_writer():
    """Sanity check for writer instantiation and various lifecycle calls."""
    with patch("pluginbuilder.FMEMappingFile") as mf, MockWriter("T", "K", mf) as wtr:

        def startIteration():
            mf.nextLineWithFilter.side_effect = [["foo", "bar"], None]

        mf.startIteration.side_effect = startIteration

        wtr.open("foobar", [])
        wtr.write(FMEFeature())
        wtr.abort()
        wtr.abort()
        wtr.close()
        wtr.close()


def test_enhanced_transformer():
    with FMEEnhancedTransformer() as xformer:
        assert xformer.factory_name == "FMEEnhancedTransformer"
        assert xformer.log.name == xformer.factory_name
        xformer.input(FMEFeature())

        with patch.object(xformer, "pyoutput") as pyoutput:
            xformer.reject_feature(FMEFeature(), "code", "message")
            feature = pyoutput.call_args.args[0]
            assert feature.getAttribute("fme_rejection_code") == "code"
            assert feature.getAttribute("fme_rejection_message") == "message"

        # Redundant closes should be safe.
        xformer.close()
        xformer.close()


def test_constructors_handle_missing_macrovalues(monkeypatch):
    """
    Classes with constructors that access `fme.macroValues` need to handle the case
    where `macroValues` is undefined on older FME.
    """
    monkeypatch.delattr(fme, "macroValues", raising=False)
    with patch("pluginbuilder.FMEMappingFile") as mf:
        MockReader("T", "K", mf)
        MockWriter("T", "K", mf)
    FMEEnhancedTransformer()
