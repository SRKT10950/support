from django.contrib.auth import get_user_model
from rest_framework import serializers
from .models import Tracker

User = get_user_model()
class TrackerSerializer(serializers.ModelSerializer):
    developer = serializers.SlugRelatedField(slug_field='username',queryset=User.objects.all())
    developer_name = serializers.SerializerMethodField()
    class Meta:
        model = Tracker
        fields = ('id','tracker_no','department','subject','description','type_of_request','developer','developer_name','status','external_status',
                  'expected_prod_deployment_date','prod_deployment_date','business_approval_date','release_pull_request',
                  'created_date','owner','approver_name','estimated_hrs','inserted_at','updated_at')
        read_only_fields = ('id','inserted_at','updated_at','developer_name')
        extra_kwargs = {'tracker_no':{'validators':[]}}
    def get_developer_name(self,obj):
        return obj.developer.get_full_name() or obj.developer.username
    def validate_tracker_no(self,value):
        if not value.strip():
            raise serializers.ValidationError('Tracker number is required.')
        return value.strip()
    def validate(self, attrs):
        if 'developer' in attrs and not attrs['developer'].is_active:
            if not self.instance or self.instance.developer_id != attrs['developer'].id:
                raise serializers.ValidationError({'developer':'Assign an active developer.'})
        return attrs
