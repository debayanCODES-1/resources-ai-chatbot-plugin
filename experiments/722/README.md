# Cleanup failure and branch failure

Local experiment for [Jenkins chatbot #722](https://github.com/jenkinsci/resources-ai-chatbot-plugin/issues/722). The fixture defines two scripted Pipeline runs. Both end with the same exception in a finally block. Only the second raises an earlier failure in a parallel branch.

Use a disposable local Jenkins controller with an empty home and the Pipeline plugins listed in origin-results.txt. The script creates two jobs and runs trusted scripts. Copy origins.groovy into init.groovy.d in that disposable home and start Jenkins. Read origin-results.txt in the home after both builds finish. Stop and discard the controller after the run.

The expected sets come from the exceptions thrown by the scripts. The assertions use messages to identify the two synthetic exceptions and do not assume stable node numbers. A real provider should preserve node IDs, including the distinction between the node reporting an error and its origin. A distinct origin is not by itself proof of causation.

This is a two-case diagnostic. It does not test retries, cancellation, bounded traversal or the eventual read-only provider. Codex assisted with the implementation and local run.
