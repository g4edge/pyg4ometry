#!/bin/sh

# Requires antlr4-tools (pip install antlr4-tools), which downloads the
# matching ANTLR jar. Keep the version in step with antlr4-python3-runtime
# in pyproject.toml.
ANTLR="antlr4 -v 4.13.1"

# Python predicates (self.column) -> Python3 target. The language option in
# the grammar is overridden on the command line.
if grep -q 'self.column' ./*.g4; then
    echo "Compiling parser with Python3 as target."
    $ANTLR RegionLexer.g4 -Dlanguage=Python3 -visitor -no-listener;
    $ANTLR RegionParser.g4 -Dlanguage=Python3 -visitor -no-listener;
    exit 0;
fi

# Java predicates -> Java target (see switch-java-and-python.sh).
if grep -q 'getCharPositionInLine()' ./*.g4; then
    echo "Compiling parser with Java as target."
    $ANTLR RegionLexer.g4 -Dlanguage=Java -visitor;
    $ANTLR RegionParser.g4 -Dlanguage=Java -visitor;
    javac ./*.java;
    exit 0;
fi

echo "Unable to decide correct target for parser!"
exit 1
