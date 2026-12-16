"""Regression checks for the archive validation used by the JIT bridge."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "src/dzctl/static/agent-runtime/java/pro/doczilla/dzsc/agent/DzscAgentBridge.java"


@unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "JDK is required")
class JitArchiveCompatibilityTest(unittest.TestCase):
    def test_language_archives_and_rejected_dependencies(self):
        source = BRIDGE.read_text(encoding="utf-8")
        start = source.index("\tprivate File[] dependencyFiles()")
        end = source.index("\n\tprivate static void collectJavaFiles", start)
        # Compile the actual method, not a separately maintained Python equivalent.
        harness = """
import java.io.*;
import java.nio.file.*;
import java.util.*;
public class ArchiveTest {
    static class Folders { static File ApplicationPath; }
%s
    static File dependencies(String root) throws Exception {
        Folders.ApplicationPath = Files.createTempDirectory(Paths.get(root), "case-").toFile();
        File dir = new File(Folders.ApplicationPath, "dzsc-agent/dependencies");
        dir.mkdirs();
        return dir;
    }
    static void rejected(String expected) {
        try {
            new ArchiveTest().dependencyFiles();
            throw new AssertionError("Accepted invalid dependencies");
        } catch(RuntimeException error) {
            if(!error.getMessage().contains(expected)) throw error;
        }
    }
    public static void main(String[] args) throws Exception {
        for(String extension : new String[] { "blar", "zip" }) {
            File dir = dependencies(args[0]);
            new File(dir, "org.zenframework.z8.lang-test." + extension).createNewFile();
            new File(dir, "pro.doczilla.base.core-test.blar").createNewFile();
            if(new ArchiveTest().dependencyFiles().length != 2) throw new AssertionError(extension);
            new File(dir, "z8.zip").createNewFile();
            rejected("z8.zip must not");
        }
        File dir = dependencies(args[0]);
        new File(dir, "pro.doczilla.base.core-test.blar").createNewFile();
        rejected(".blar or .zip");
        dependencies(args[0]);
        rejected("dependencies not found");
    }
}
""" % source[start:end]
        with tempfile.TemporaryDirectory(prefix="dzctl-archive-test-") as directory:
            path = Path(directory)
            java_file = path / "ArchiveTest.java"
            java_file.write_text(harness, encoding="utf-8")
            subprocess.run(["javac", "-d", directory, str(java_file)], check=True, capture_output=True)
            subprocess.run(["java", "-cp", directory, "ArchiveTest", directory], check=True, capture_output=True)


if __name__ == "__main__":
    unittest.main()
