import jenkins.model.Jenkins
import org.jenkinsci.plugins.workflow.job.WorkflowJob
import org.jenkinsci.plugins.workflow.cps.CpsFlowDefinition
import org.jenkinsci.plugins.workflow.actions.ErrorAction
import org.jenkinsci.plugins.workflow.graph.FlowGraphWalker
import java.util.concurrent.TimeUnit

def j = Jenkins.get()
def resultFile = new File(j.rootDir, 'origin-results.txt')
Thread.start {
  try {
    resultFile.text = "Jenkins " + Jenkins.VERSION + "\n"
    ['workflow-cps','workflow-job','workflow-api'].each { id ->
      resultFile << id + " " + j.pluginManager.getPlugin(id).version + "\n"
    }
    [false,true].each { failBranch ->
      def name = failBranch ? 'branch-then-cleanup' : 'cleanup-only'
      def job = j.createProject(WorkflowJob, name)
      def script = """
        try {
          parallel linux: { if ($failBranch) throw new IllegalStateException('test failure') },
                   windows: { return 1 }
        } finally {
          throw new IllegalArgumentException('cleanup failure')
        }
      """
      job.definition = new CpsFlowDefinition(script, false)
      def run = job.scheduleBuild2(0).get(90, TimeUnit.SECONDS)
      def flow = run.execution
      def origins = [:]
      resultFile << "\n" + name + " result=" + run.result + "\n"
      for (def node : new FlowGraphWalker(flow)) {
        def action = node.getAction(ErrorAction)
        if (!action) continue
        def origin = ErrorAction.findOrigin(action.error,flow)
        resultFile << "node=" + node.id + " type=" + node.class.simpleName + " parents=" + node.parents*.id + " origin=" + origin?.id + " error=" + action.error.message + "\n"
        if (origin) origins[origin.id] = action.error.message
      }
      resultFile << "origins=" + origins.toString() + "\n"
      assert run.result.toString() == 'FAILURE'
      assert flow.currentHeads[0].getAction(ErrorAction).error.message == 'cleanup failure'
      assert origins.values().toList().sort() == (failBranch ? ['cleanup failure','test failure'] : ['cleanup failure'])
    }
    resultFile << "PASS\n"
  } catch (Throwable t) {
    resultFile.append("FAILED " + t.toString() + "\n")
    t.printStackTrace()
  }
}
