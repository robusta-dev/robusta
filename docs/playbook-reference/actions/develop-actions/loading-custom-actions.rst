.. _Loading Custom Actions into Robusta:

Loading Custom Actions into Robusta
####################################

Prerequisites
--------------

You have a :ref:`Playbook Repository <Creating Playbook Repositories>` with at least one action.

This repository can be in git, or just a local folder.

Loading Custom Actions into Robusta
-------------------------------------

You can load your playbook in one of two ways:

1. From a git repository, :ref:`as described in the configuration guide <Loading External Actions>`
2. From a local directory, using ``kubectl cp``

We'll describe the second option which is convenient for development.

Using a local directory
^^^^^^^^^^^^^^^^^^^^^^^^^

Enable persistent playbooks storage in the Robusta's Helm values (generated_values.yaml):

.. code-block:: yaml

    playbooksPersistentVolume: true

Apply the change:

.. code-block:: bash

     helm upgrade robusta robusta/robusta --values=generated_values.yaml --set clusterName=<YOUR_CLUSTER_NAME>

Wait for the new runner pod, then copy your repository into its storage directory, a persistent volume mounted at ``/etc/robusta/playbooks/storage``. Run the same commands again after you change your code:

.. code-block:: bash

     kubectl rollout status deployment/robusta-runner
     RUNNER_POD=$(kubectl get pods -l robustaComponent=runner --sort-by=.metadata.creationTimestamp -o jsonpath='{.items[-1:].metadata.name}')
     kubectl cp ./my-playbooks-project-root $RUNNER_POD:/etc/robusta/playbooks/storage -c runner

Add ``-n <namespace>`` to the ``helm`` and ``kubectl`` commands on this page if Robusta isn't in your current namespace.

A new copy does not remove files you deleted or renamed locally. In that case, remove the old copy before you copy again:

.. code-block:: bash

     kubectl exec deployment/robusta-runner -c runner -- rm -rf /etc/robusta/playbooks/storage/my-playbooks-project-root

The runner notices the new files and reloads on its own. The actions inside the repository are then ready for use.
